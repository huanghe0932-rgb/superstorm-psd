"""Local subject extraction, with separate background and movable RGBA tiles."""
import hashlib
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


# Only pass these exact bytes to OpenCV. Never load an arbitrary ONNX graph.
U2NETP_SHA256 = "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8"
_MODEL_SIZE = 4_574_861
_MAX_OBJECTS = 12


def _find_model():
    root = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
    for folder in (root / "models", Path.home() / ".u2net"):
        path = folder / "u2netp.onnx"
        if path.is_file():
            return path
    return None


def _weights(path):
    if str(path).replace("\\", "/").startswith("//"):
        raise ValueError("请选择本机上的 u2netp.onnx")
    path = Path(path)
    if not path.is_file():
        raise ValueError("找不到本机 u2netp.onnx 文件")
    with path.open("rb") as stream:
        data = stream.read(_MODEL_SIZE + 1)
    if len(data) != _MODEL_SIZE or hashlib.sha256(data).hexdigest() != U2NETP_SHA256:
        raise ValueError("u2netp.onnx 校验失败，请核对模型版本与 SHA-256")
    return data


def _saliency(rgb, data):
    net = cv2.dnn.readNetFromONNX(np.frombuffer(data, np.uint8))
    sample = cv2.resize(rgb, (320, 320), interpolation=cv2.INTER_AREA).astype(np.float32)
    sample /= max(1.0, float(sample.max()))
    sample -= (0.485, 0.456, 0.406)
    sample /= (0.229, 0.224, 0.225)
    net.setInput(cv2.dnn.blobFromImage(sample))
    # The fused saliency map of the pinned model, not one of its side outputs.
    prob = net.forward("1959")[0, 0]
    if not np.isfinite(prob).all() or prob.max() < 0.55 or prob.min() > 0.25:
        return None
    confidence = np.clip((prob - 0.18) * (255 / 0.52), 0, 255).astype(np.uint8)
    return cv2.resize(confidence, (rgb.shape[1], rgb.shape[0]))


def _flat_background(rgb):
    """Fit a bilinear surface to the outer edges, rejecting border intrusions."""
    h, w = rgb.shape[:2]
    x, y = np.arange(w), np.arange(h)
    u = np.concatenate((x, x, np.zeros(h), np.full(h, w-1))) / (w-1)
    v = np.concatenate((np.zeros(w), np.full(w, h-1), y, y)) / (h-1)
    edges = np.vstack((rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]))
    basis = np.column_stack((np.ones_like(u), u, v, u*v))
    valid = np.ones(len(u), bool)
    for _ in range(4):
        fit = np.linalg.lstsq(basis[valid], edges[valid], rcond=None)[0]
        residual = np.abs(edges - basis @ fit).max(axis=1)
        valid = residual <= max(4, np.percentile(residual, 75))
    if np.mean(residual < 10) < 0.80:
        return None, None
    # Interpolate a small grid instead of allocating four full-size float planes.
    a, b, c, d = fit
    t = np.linspace(0, 1, 128)
    grid = a + b*t[None, :, None] + t[:, None, None]*(c + d*t[None, :, None])
    plate = cv2.resize(np.clip(grid.round(), 0, 255).astype(np.uint8), (w, h))
    delta = cv2.absdiff(rgb, plate).max(axis=2)
    if cv2.countNonZero((delta > 10).astype(np.uint8)) > 0.82 * delta.size:
        return None, None
    return plate, delta


def _flat_matte(delta, saliency):
    # Follow the source contour all the way through reflections and shadows.
    # Using the raw saliency alone can leave a colored hole in a glossy object.
    kernel = np.ones((5, 5), np.uint8)
    local = cv2.dilate(delta, kernel)
    matte = cv2.divide(delta, local, scale=255)
    matte[cv2.erode(delta, kernel) > 4] = 255
    matte[delta <= 4] = 0
    if saliency is not None:
        # Capture soft cast shadows with lower opacity than the object they touch.
        shadow = (saliency < 64) & (delta < 78)
        matte[shadow] = np.minimum(matte[shadow], 3*delta[shadow])
        matte[cv2.erode(saliency, kernel) == 255] = 255
    return matte


def _components(mask):
    """Bound component analysis and the combined PSD tile area on noisy inputs."""
    h, w = mask.shape
    scale = min(1.0, 1280 / max(w, h))
    small = cv2.resize(mask, (max(1, round(w*scale)), max(1, round(h*scale))),
                       interpolation=cv2.INTER_AREA)
    # Grow the labels slightly to group nearby flecks, never the actual cutout.
    joined = cv2.dilate((small > 0).astype(np.uint8), np.ones((3, 3), np.uint8))
    n, labels, stats, _ = cv2.connectedComponentsWithStats(joined)
    ids = np.argsort(-stats[1:, cv2.CC_STAT_AREA]) + 1
    lut = np.zeros(n, np.uint8)
    for pos, i in enumerate(ids[:_MAX_OBJECTS], 1):
        lut[i] = pos
    groups = cv2.resize(lut[labels], (w, h), interpolation=cv2.INTER_NEAREST)
    groups[mask == 0] = 0
    budget = 26_000_000
    for i in range(1, min(n, _MAX_OBJECTS+1)):
        region = cv2.compare(groups, i, cv2.CMP_EQ)
        area = cv2.countNonZero(region)
        if area < max(12, mask.size * 0.00015) or area > mask.size * 0.94:
            continue
        x, y, rw, rh = cv2.boundingRect(region)
        if min(rw, rh) < 3 or rw*rh > budget or area < rw*rh*0.025:
            continue
        budget -= rw*rh
        yield x, y, region[y:y+rh, x:x+rw].copy()


def _inpaint(rgb, mask):
    # A broad low-frequency fill for the hidden area. Keep the visible
    # background at the original resolution, including all its fine texture.
    h, w = mask.shape
    scale = min(1.0, 640 / max(h, w))
    size = max(1, round(w*scale)), max(1, round(h*scale))
    small = cv2.resize(rgb, size, interpolation=cv2.INTER_AREA)
    blocked = cv2.resize(mask, size, interpolation=cv2.INTER_AREA)
    blocked = cv2.dilate(blocked, np.ones((5, 5), np.uint8))
    if cv2.countNonZero(blocked) == blocked.size:
        return None
    filled = cv2.inpaint(small, blocked, 3, cv2.INPAINT_NS)
    return cv2.resize(cv2.GaussianBlur(filled, (5, 5), 0), (w, h))


def _unmix(tile, plate):
    """Remove the old backdrop tint from soft edges, preserving the composite."""
    for start in range(0, len(tile), 128):
        part = tile[start:start+128]
        edge = (part[:, :, 3] > 0) & (part[:, :, 3] < 255)
        if not edge.any():
            continue
        old = part[edge].astype(np.float32)
        back = plate[start:start+128][edge].astype(np.float32)
        diff = old[:, :3] - back
        # Smallest opacity that keeps all foreground channels in RGB gamut.
        room = np.where(diff > 0, 255 - back, back)
        minimum = (np.abs(diff) / np.maximum(1, room)).max(axis=1)
        alpha = np.maximum(old[:, 3], np.ceil(255 * minimum))
        old[:, 3] = alpha
        old[:, :3] = back + diff * (255 / alpha[:, None])
        part[edge] = np.clip(old.round(), 0, 255).astype(np.uint8)


def separate(image, *, model=None, mode="auto"):
    """Return background, (x, y, RGBA) tiles, extraction method and warnings."""
    if mode not in ("auto", "flat"):
        raise ValueError("mode must be auto or flat")
    w, h = image.size
    if min(w, h) < 3 or max(w, h) > 8192 or w*h > 18_000_000:
        raise ValueError("Use 3–8192 px per side, up to 18 MP")
    warnings = []
    path = None if mode == "flat" else (model if model is not None else _find_model())
    weights = None
    if path is not None:
        try:
            weights = _weights(path)
        except (OSError, ValueError) as exc:
            if model is not None:
                raise ValueError(str(exc)) from exc
            warnings.append("本地模型未通过检查，已跳过该模型。")
    rgba = np.array(image if image.mode == "RGBA" else image.convert("RGBA"))
    source_alpha = rgba[:, :, 3]
    plate = saliency = None
    if cv2.countNonZero(source_alpha) <= source_alpha.size * 0.94:
        method, mask = "alpha", source_alpha.copy()
    else:
        rgb = cv2.cvtColor(rgba, cv2.COLOR_RGBA2RGB)
        plate, delta = _flat_background(rgb)
        if weights is not None:
            try:
                saliency = _saliency(rgb, weights)
            except cv2.error as exc:
                if model is not None:
                    raise ValueError("无法运行 u2netp.onnx，请检查 OpenCV 版本") from exc
                warnings.append("本机无法运行主体识别模型，已尝试按底色分离。")
        if delta is not None:
            # Keep separate illustrations if no one subject dominates the page.
            if saliency is not None:
                hits = np.count_nonzero((delta > 10) & (saliency > 128))
                if hits < max(12, 0.65*np.count_nonzero(delta > 10)):
                    saliency = None
            method = "flat" if saliency is None else "u2netp"
            mask = _flat_matte(delta, saliency)
        elif saliency is not None:
            method = "u2netp"
            plate = _inpaint(rgb, saliency)
            mask = saliency if plate is not None else np.zeros((h, w), np.uint8)
        else:
            mask = np.zeros((h, w), np.uint8)
        # A pinhole or a slightly transparent edge does not make the whole
        # canvas a cutout. Keep those pixels on the plate with alpha intact.
        mask[source_alpha != 255] = 0
        del rgb, delta
    objects = []
    for x, y, selected in _components(mask):
        sl = np.s_[y:y+selected.shape[0], x:x+selected.shape[1]]
        if saliency is not None and cv2.mean(saliency[sl], mask=selected)[0] < 32:
            continue
        chosen = selected != 0
        tile = rgba[sl].copy()
        np.copyto(tile, 0, where=~chosen[:, :, None])
        if plate is None:
            np.copyto(rgba[sl], 0, where=chosen[:, :, None])
        else:
            tile[:, :, 3] = cv2.bitwise_and(mask[sl], selected)
            _unmix(tile, plate[sl])
            np.copyto(rgba[sl][:, :, :3], plate[sl], where=chosen[:, :, None])
        objects.append((x, y, Image.fromarray(tile)))
    if not objects:
        method = "none"
        warnings.append("未找到可独立移动的主体，图片内容保留在底图中。")
    elif method != "alpha":
        warnings.append("主体遮挡处为估算背景，移动后请检查边缘和纹理。")
    if mode == "auto" and method in ("flat", "none") and weights is None:
        warnings.append("未使用 U²-Net 模型，复杂背景建议提供校验通过的 u2netp.onnx。")
    return Image.fromarray(rgba), objects, method, warnings
