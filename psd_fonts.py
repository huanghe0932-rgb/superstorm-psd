"""Local, read-only PSD type-run inspection and spreadsheet-safe CSV export."""
import csv
import os
from pathlib import Path
import unicodedata

from psd_tools import PSDImage


def _files(inputs, warnings):
    if isinstance(inputs, (str, os.PathLike)):
        inputs = [inputs]
    files = {}
    used = set()

    def add(path):
        key = path.resolve()
        if key in files:
            return
        label = path.name
        n = 1
        while label.casefold() in used:
            n += 1
            label = f"{path.stem} ({n}){path.suffix}"
        used.add(label.casefold())
        files[key] = label

    def inaccessible(error):
        warnings.append(f"无法读取部分目录，已跳过 ({type(error).__name__})")

    for value in inputs:
        path = Path(value)
        if path.is_dir():
            for root, dirs, names in os.walk(path, onerror=inaccessible):
                dirs.sort()
                for name in sorted(names):
                    if name.lower().endswith(".psd"):
                        item = Path(root) / name
                        if item.is_symlink() or not item.is_file():
                            warnings.append(f"{name} · 已跳过符号链接或非常规文件")
                        else:
                            add(item)
        elif path.is_file() and path.suffix.lower() == ".psd":
            add(path)
        else:
            raise ValueError(f"请提供有效的 PSD 文件或目录 / Invalid PSD input · {path.name}")
    if not files:
        raise ValueError("未找到 PSD 文件 / No PSD files found" +
                         (f" · {warnings[0]}" if warnings else ""))
    return files


def _font_runs(layer):
    # Photoshop offsets count UTF-16 code units, including a possible final CR.
    engine = layer.engine_dict
    raw = engine["Editor"]["Text"].value.encode("utf-16-le")
    style = engine["StyleRun"]
    runs, lengths = style["RunArray"], style["RunLengthArray"]
    fonts = layer.resource_dict["FontSet"]
    if len(runs) != len(lengths):
        raise ValueError("样式段与长度数量不一致")
    start = 0
    for run, length in zip(runs, lengths):
        end = start + 2 * int(length)
        if end < start or end > len(raw) + 2:
            raise ValueError("文字样式长度异常")
        text = raw[start:end].decode("utf-16-le").strip("\r\n\x00")
        start = end
        if not text.strip():
            continue
        try:
            index = int(run["StyleSheet"]["StyleSheetData"]["Font"])
            if not 0 <= index < len(fonts):
                raise IndexError
            name = fonts[index]["Name"].value.strip("\x00 ")
        except (KeyError, TypeError, ValueError, IndexError, AttributeError):
            yield text, None
            continue
        yield text, name if name and name != "AdobeInvisFont" else None
    if raw[start:].decode("utf-16-le").strip("\r\n\x00 "):
        raise ValueError("样式段未覆盖全部文字")


def _scan_document(psd, label, rows, warnings):
    found = False
    for layer in psd.descendants():
        if layer.kind not in ("type", "smartobject"):
            continue
        names = [layer.name.rstrip("\x00")]
        parent = layer.parent
        while parent is not None and parent is not psd:
            names.append(parent.name.rstrip("\x00"))
            parent = parent.parent
        location = " / ".join(reversed(names))
        prefix = f"{label} · {location} · "
        if layer.kind == "smartobject":
            warnings.append(prefix + "未扫描智能对象内部 / Smart object not opened")
            continue
        found = True
        try:
            empty = True
            unresolved = False
            for text, font in _font_runs(layer):
                empty = False
                if not font:
                    unresolved = True
                    continue
                rows.append({"file": label, "layer": location, "text": text, "font": font})
            if empty:
                warnings.append(prefix + "无非空文字 / Empty text")
            elif unresolved:
                warnings.append(prefix + "有占位或无法解析的字体，已跳过该段 / Unresolved font")
        except Exception as exc:
            warnings.append(prefix + f"文字样式无法完整解析 / Incomplete text ({type(exc).__name__})")
    if not found:
        warnings.append(f"{label} · 未发现可编辑文字图层 / No editable text layers")


def scan_fonts(inputs):
    """Return names, text runs and caveats. Never include source directories."""
    rows, warnings = [], []
    files = _files(inputs, warnings)
    for path, label in files.items():
        try:
            _scan_document(PSDImage.open(path), label, rows, warnings)
        except Exception as exc:
            warnings.append(f"{label} · 文件未能完整读取 / Incomplete PSD ({type(exc).__name__})")
    return {"files": len(files), "rows": rows,
            "fonts": sorted({row["font"] for row in rows}, key=str.casefold),
            "warnings": warnings}


def _safe_cell(value):
    value = value.replace("\x00", "").replace("\r\n", " ").replace("\r", " ")
    value = value.replace("\n", " ").replace("\t", " ")
    for char in value:
        if char.isspace() or unicodedata.category(char) in ("Cc", "Cf"):
            continue
        if char in "=+-@＝＋－＠":
            return "'" + value
        break
    return value


def write_font_csv(report, output):
    """Exclusively create a UTF-8 BOM CSV, including any scan warnings."""
    path = Path(output)
    if path.suffix.lower() != ".csv":
        raise ValueError("请使用 .csv 文件名 / Expected .csv")
    try:
        stream = path.open("x", encoding="utf-8-sig", newline="")
    except FileExistsError:
        raise FileExistsError(f"文件已存在，请另取名称 / File exists · {path.name}") from None
    except OSError as exc:
        raise OSError(f"无法新建 CSV / Cannot create CSV ({type(exc).__name__})") from None
    try:
        with stream:
            writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
            writer.writerow(["文件名", "图层", "示例文案", "PostScript 字体名称", "提示"])
            for row in report["rows"]:
                writer.writerow([_safe_cell(row[k]) for k in ("file", "layer", "text", "font")] + [""])
            for warning in report["warnings"]:
                writer.writerow(["", "", "", "", _safe_cell(warning)])
    except Exception:
        path.unlink(missing_ok=True)
        raise
