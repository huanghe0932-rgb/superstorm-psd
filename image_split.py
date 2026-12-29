"""Reconstruct native type and cutouts from a local raster image."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re

import cv2
import numpy as np
from PIL import Image, ImageOps
import photoshopapi as ps

import superstorm_psd as writer
from split_regions import separate
from split_ocr import recognize


@dataclass
class Plan:
    preview: Image.Image
    background: Image.Image
    objects: list
    texts: list
    warnings: list[str]
    method: str


def _lettering(image, row):
    """Extract ink on a quiet field. Keep uncertain lettering as pixels."""
    x, y, w, h = (row[k] for k in ("x", "y", "width", "height"))
    if (w < 3 or h < 4 or x < 0 or y < 0 or x+w > image.width or
            y+h > image.height or w*h > 3_000_000):
        return
    pad = max(3, min(24, round(h*.12)))
    left, top = max(x-pad, 0), max(y-pad, 0)
    box = (left, top, min(x+w+pad, image.width), min(y+h+pad, image.height))
    crop = np.array(image.crop(box))
    if crop[:, :, 3].min() < 255:
        return
    rgb = np.ascontiguousarray(crop[:, :, :3])
    ring = np.vstack((rgb[:2].reshape(-1, 3), rgb[-2:].reshape(-1, 3),
                      rgb[:, :2].reshape(-1, 3), rgb[:, -2:].reshape(-1, 3)))
    bg = np.median(ring, axis=0).astype(np.int16)
    dist = np.abs(rgb.astype(np.int16)-bg).max(axis=2).astype(np.uint8)
    noise = np.percentile(np.abs(ring.astype(np.int16)-bg).max(axis=1), 75)
    cutoff, binary = cv2.threshold(dist, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    # Padding recovers clipped strokes but must not erase a nearby logo or
    # a second line. Only lift components rooted in the recognition box.
    n, labels = cv2.connectedComponents(binary)
    interior = labels[y-top:y-top+h, x-left:x-left+w]
    hit = np.bincount(interior.ravel(), minlength=n)
    sizes = np.bincount(labels.ravel(), minlength=n)
    keep = (hit > 0) & (hit >= .35*sizes)
    keep[0] = False
    ink = keep[labels]
    excluded = (binary != 0) & ~ink
    binary[excluded] = 0
    if not .015 <= ink.mean() <= .78 or cutoff < noise*1.3:
        return
    color = np.median(rgb[ink & (dist >= np.percentile(dist[ink], 60))], axis=0)
    if np.max(np.abs(color-bg)) < 24:
        return
    # Capture the antialiasing fringe as the initial preview of the type layer.
    radius = max(1, min(4, h//23))
    mask = cv2.dilate(binary, np.ones((radius*2+1,)*2, np.uint8))
    mask[excluded] = 0
    if np.all(mask):
        return
    if noise < 4 and np.percentile(dist[~ink], 70) < 5:
        clean = rgb.copy()
        clean[mask > 0] = bg
    else:
        clean = cv2.inpaint(rgb, mask, max(2, radius), cv2.INPAINT_TELEA)
    l, t, bw, bh = cv2.boundingRect(binary)
    crop[:, :, 3] = mask
    return dict(text=row["text"], original=row["text"], x=left+l, y=top+t,
                width=bw, height=bh, color="#%02X%02X%02X" % tuple(color.astype(int)),
                patch=(left, top, Image.fromarray(crop)), clean=Image.fromarray(clean), box=box)


def analyze_image(source, *, ocr=True, model=None, mode="auto", language="auto", regions=None):
    path = Path(source)
    if not path.is_file() or path.stat().st_size > 128 * 1024 * 1024:
        raise ValueError("Choose a local PNG, JPG or WebP up to 128 MiB.")
    with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as raw:
        if (min(raw.size) < 16 or max(raw.size) > 8192 or
                raw.width*raw.height > writer.MAX_PIXELS or getattr(raw, "is_animated", False)):
            raise ValueError("Use a still image, 16–8192 px per side, up to 18 MP.")
        image = ImageOps.exif_transpose(raw).convert("RGBA")
    image.info.clear()
    warnings, texts = [], []
    cleaned = image.copy()
    if regions is not None:
        if not isinstance(regions, list) or len(regions) > 40:
            raise ValueError("Expected a JSON array of up to 40 text boxes.")
        rows = regions
    elif ocr:
        sample = Image.new("RGB", image.size, "white")
        sample.paste(image, mask=image.getchannel("A"))
        rows, warnings = recognize(sample, language)
    else:
        rows = []
    area = 0
    for row in rows[:40]:
        if (not isinstance(row, dict) or not isinstance(row.get("text"), str)
                or not 0 < len(row["text"].strip()) <= 512 or "\x00" in row["text"]
                or any(type(row.get(k)) is not int for k in ("x", "y", "width", "height"))):
            raise ValueError("Each text box needs text and integer x, y, width, height.")
        area += max(0, row["width"]) * max(0, row["height"])
        if area > 8_000_000:
            if regions is not None:
                raise ValueError("Text boxes exceed 8 MP.")
            break
        item = _lettering(image, row)
        if item is None:
            if regions is not None:
                raise ValueError("Check text box bounds, opacity and ink contrast.")
            continue
        x, y, w, h = (item[k] for k in ("x","y","width","height"))
        if any(x < r["x"]+r["width"] and r["x"] < x+w and
               y < r["y"]+r["height"] and r["y"] < y+h for r in texts):
            if regions is not None:
                raise ValueError("Overlapping text boxes.")
            continue
        cleaned.paste(item.pop("clean"), item.pop("box"), item["patch"][2].getchannel("A"))
        texts.append(item)
    if len(rows) > len(texts):
        warnings.append(f"{len(rows)-len(texts)} 行文字边界不清、重叠或超限，保留在图像中。")
    if texts:
        warnings.append("重新编辑文字时会按近似字体排版，请核对字体、字距和换行。")
    bg, objects, method, notes = separate(cleaned, model=model, mode=mode)
    if not objects and not texts:
        raise ValueError("未识别到可拆分的主体或文字。请试用清晰海报、透明图或启用 AI 模型。"
                         + " ".join(notes + warnings))
    return Plan(image, bg, objects, texts, warnings + notes, method)


def _type(row, name, width, height, warnings):
    text = row["text"].strip()
    if not text or len(text) > 512 or any(ord(c) < 32 for c in text):
        raise ValueError("Each corrected line must contain 1–512 printable characters.")
    x, y, w, h = (row[k] for k in ("x", "y", "width", "height"))
    family = "MicrosoftYaHei" if re.search(r"[\u3400-\u9fff]", text) else "Arial-BoldMT"
    face = writer._font(family, 100, text, warnings)
    bb = face.getbbox(text)
    size = max(1, min(1200, round(100*min(w/max(1, bb[2]-bb[0]), h/max(1, bb[3]-bb[1])))))
    tw = min(width-x, max(w+size//2, int(w*1.1)))
    th = min(height-y, max(h+size//2, int(size*1.45)))
    spec = dict(name=name, text="${value}", color=row["color"], font=family, size=size)
    layer, tile, _ = writer._text(spec, (x,y,tw,th), {"value":text}, warnings)
    if text == row["original"]:
        return layer, row["patch"], text
    return layer, (x, y, tile), text


def export_split(plan, output):
    dst, preview = writer._targets(output)
    w, h = plan.preview.size
    canvas = Image.new("RGBA", (w,h))
    doc = ps.LayeredFile_8bit(ps.enum.ColorMode.rgb, w, h)
    native, tiles, expected, warnings = [], {}, [], list(plan.warnings)
    budget = 80_000_000

    def add(name, patch, layer=None, text=None):
        nonlocal budget
        x, y, tile = patch
        budget -= tile.width * tile.height
        if budget < 0:
            raise ValueError("Combined layer area exceeds 80 MP.")
        if layer is None:
            tiles[name] = (x, y, None)
            planes = np.array(tile).transpose(2, 0, 1).copy()
            layer = ps.ImageLayer_8bit(planes, name, width=tile.width, height=tile.height,
                                       pos_x=x+tile.width//2, pos_y=y+tile.height//2)
        else:
            tiles[name] = patch
        canvas.alpha_composite(tile, (x,y))
        native.append(layer)
        expected.append(dict(name=name, kind="type" if text is not None else "pixel", text=text))

    add("背景 Background", (0,0,plan.background))
    for i, obj in enumerate(plan.objects, 1):
        add(f"主体 Object {i:02}", obj)
    for i, row in enumerate(plan.texts, 1):
        if not row["text"].strip():
            add(f"原字 Pixels {i:02}", row["patch"])
            continue
        name = f"文字 Text {i:02}"
        layer, patch, text = _type(row, name, w, h, warnings)
        add(name, patch, layer, text)
    for layer in reversed(native):
        doc.add_layer(layer)
    info = writer._save_prepared(dst, preview, doc, canvas, tiles, expected, warnings)
    info.update(method=plan.method, objects=len(plan.objects),
                editable_text=sum(layer["kind"] == "type" for layer in expected))
    return info


def split_image(source, output, *, corrections=(), **options):
    writer._targets(output)
    plan = analyze_image(source, **options)
    for change in corrections:
        key, sep, value = change.partition("=")
        if not sep or not key.isdecimal() or not 1 <= int(key) <= len(plan.texts):
            raise ValueError("Use --set N=TEXT with a detected line number starting at 1.")
        plan.texts[int(key)-1]["text"] = value
    return export_split(plan, output)
