"""Local text detection with Windows OCR or an optional Tesseract installation."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import re
import subprocess

from PIL import Image

# Send a metadata-free PNG through stdin. Neither the path nor any recognized
# text is inserted into the command, and no temporary image is left on disk.
_WINDOWS_OCR = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$method = [System.WindowsRuntimeSystemExtensions].GetMethods() |
    Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and
        $_.GetParameters().Count -eq 1 -and $_.GetGenericArguments().Count -eq 1 } |
    Select-Object -First 1
function Wait-Result($operation, [Type]$type) {
    $task = $method.MakeGenericMethod($type).Invoke($null, @($operation))
    $task.GetAwaiter().GetResult()
}
$ocr = [Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$decoder = [Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics.Imaging,ContentType=WindowsRuntime]
$memory = [IO.MemoryStream]::new()
[Console]::OpenStandardInput().CopyTo($memory)
$memory.Position = 0
$stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($memory)
try {
    $d = Wait-Result ($decoder::CreateAsync($stream)) $decoder
    $bitmap = Wait-Result ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $langs = $ocr::AvailableRecognizerLanguages
    $want = $env:SUPERSTORM_OCR_LANG
    if ($want -eq 'auto') {
        $chosen = @($langs | Where-Object LanguageTag -like 'en-*' | Select-Object -First 1)
        $chosen += @($langs | Where-Object LanguageTag -like 'zh-*' | Select-Object -First 1)
        if (!$chosen) { $chosen = $langs | Select-Object -First 1 }
    } else {
        $chosen = $langs | Where-Object { $_.LanguageTag -eq $want -or
            $_.LanguageTag.StartsWith($want+'-', [StringComparison]::OrdinalIgnoreCase) } |
            Select-Object -First 1
    }
    $runs = foreach ($lang in $chosen) {
        $tag = $lang.LanguageTag
        $engine = $ocr::TryCreateFromLanguage($lang)
        if (!$engine) { continue }
        $result = Wait-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        $lines = foreach ($line in $result.Lines) {
            $words = foreach ($word in $line.Words) {
                $b = $word.BoundingRect
                [pscustomobject]@{ x=$b.X; y=$b.Y; w=$b.Width; h=$b.Height; text=$word.Text }
            }
            [pscustomobject]@{ words=@($words) }
        }
        [pscustomobject]@{ tag=$tag; lines=@($lines) }
    }
    ConvertTo-Json -InputObject @($runs) -Compress -Depth 6
} finally {
    if ($bitmap) { $bitmap.Dispose() }
    $stream.Dispose()
    $memory.Dispose()
}
"""
_CJK = re.compile(r"[\u3400-\u9fff\u3000-\u303f\u3040-\u30ff\uff01-\uff65]")


def _run(command, data=b"", **env):
    result = subprocess.run(
        command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        timeout=25, check=True, env={**os.environ, **env},
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return result.stdout.decode("utf-8-sig")


def _windows(png, language):
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    output = _run([str(shell), "-NoLogo", "-NoProfile", "-NonInteractive",
                   "-Command", _WINDOWS_OCR], png, SUPERSTORM_OCR_LANG=language)
    return json.loads(output)


def _tesseract_path():
    # Windows' usual executable lookup may run a file from the working
    # directory before the real binary. Search absolute PATH entries only.
    name = "tesseract.exe" if os.name == "nt" else "tesseract"
    for folder in os.get_exec_path():
        candidate = Path(folder) / name
        if candidate.is_absolute() and candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)


def _tesseract(png, language):
    binary = _tesseract_path()
    if not binary:
        return []
    available = _run([binary, "--list-langs"]).splitlines()
    if language == "auto":
        wanted = ["eng", "chi_sim", "chi_tra"]
    else:
        code = language.lower().split("-")[0]
        chinese = "chi_tra" if language.lower() in {"zh-hant", "zh-tw", "zh-hk"} else "chi_sim"
        wanted = [{"en": "eng", "zh": chinese}.get(code, language)]
    packs = [p for p in wanted if p in available]
    if not packs:
        return []
    output = _run([binary, "stdin", "stdout", "-l", "+".join(packs), "--psm", "11", "tsv"], png)
    lines = {}
    for row in output.splitlines():
        fields = row.split("\t", 11)
        if len(fields) != 12 or fields[0] != "5" or float(fields[10]) < 40:
            continue
        x, y, w, h = map(int, fields[6:10])
        line = lines.setdefault(tuple(fields[1:5]), {"words": []})
        line["words"].append(dict(x=x, y=y, w=w, h=h, text=fields[11]))
    return [{"tag": "tesseract", "lines": list(lines.values())}]


def _group(words):
    """Group horizontal words and keep distinct columns on separate layers."""
    boxes = []
    for word in words:
        text = "".join(c for c in word["text"] if c.isprintable()).strip()
        x, y, w, h = (round(word[key]) for key in ("x", "y", "w", "h"))
        if text and w > 0 and h > 0:
            boxes.append((x, y, x+w, y+h, text))
    if not boxes:
        return
    left, top, right, bottom, text = boxes[0]
    for x, y, r, b, value in boxes[1:]:
        gap = x - right
        height = max(bottom-top, b-y)
        if gap > 2*height or x < left or y >= bottom or b <= top:
            yield left, top, right, bottom, text
            left, top, right, bottom, text = x, y, r, b, value
            continue
        # WinRT often breaks one English word into single characters
        # when it is read using the Chinese language pack.
        compact = (_CJK.search(text[-1]) and _CJK.search(value[0])
                   or text[-1].isdigit() and value[0].isdigit())
        if gap > (0.50 if compact else 0.26)*height:
            text += " "
        if value == "一" and r-x >= 3*(b-y) and text.isascii():
            value = "–"
        text += value
        top, right, bottom = min(top, y), max(right, r), max(bottom, b)
    yield left, top, right, bottom, text


def _overlap(a, b):
    x = min(a["x"]+a["width"], b["x"]+b["width"]) - max(a["x"], b["x"])
    y = min(a["y"]+a["height"], b["y"]+b["height"]) - max(a["y"], b["y"])
    area = min(a["width"]*a["height"], b["width"]*b["height"])
    return x > 0 and y > 0 and x*y > 0.55*area


def _lines(runs, source_size, ocr_size):
    w, h = source_size
    sx, sy = w/ocr_size[0], h/ocr_size[1]
    candidates = []
    for run in runs:
        for line in run["lines"]:
            for x, y, r, b, text in _group(line["words"]):
                left, top = max(0, round(x*sx)), max(0, round(y*sy))
                width, height = min(w, round(r*sx))-left, min(h, round(b*sy))-top
                if width < 3 or height < 4 or len(text) > 512 or not any(c.isalnum() for c in text):
                    continue
                row = dict(text=text, x=left, y=top, width=width, height=height)
                # Prefer the Chinese result for Chinese lines and the English
                # result for Latin lines. WinRT provides no word confidences.
                han = sum("\u3400" <= c <= "\u9fff" for c in text)
                preferred = "zh" if han else "en"
                score = (run["tag"].startswith(preferred), han >= 2, width)
                candidates.append((score, row))
    accepted = []
    for _, row in sorted(candidates, key=lambda item: item[0], reverse=True):
        if not any(_overlap(row, other) for other in accepted):
            accepted.append(row)
    return sorted(accepted, key=lambda r: (r["y"], r["x"]))


def recognize(image: Image.Image, language: str = "auto") -> tuple[list[dict], list[str]]:
    """Return horizontal line boxes in upright source pixels, plus warnings."""
    if not isinstance(language, str) or not re.fullmatch(r"[a-zA-Z]{2,8}([_-][a-zA-Z0-9]{2,8}){0,2}", language):
        raise ValueError("OCR 语言代码无效")
    if min(image.size) < 8 or max(image.size) > 8192 or image.width * image.height > 18_000_000:
        return [], ["图片尺寸超出 OCR 范围，跳过文字识别。"]
    sample = image.convert("RGB")
    sample.info.clear()
    sample.thumbnail((2560, 2560), Image.Resampling.LANCZOS)
    with io.BytesIO() as data:
        sample.save(data, "PNG", compress_level=1)
        png = data.getvalue()
    engines = [_windows, _tesseract] if os.name == "nt" else [_tesseract]
    for engine in engines:
        try:
            runs = engine(png, language)
            if not runs:
                continue
            lines = _lines(runs, image.size, sample.size)
            if not lines:
                return [], ["OCR 未识别到可用的横排文字，原文字保留为像素。"]
            return lines, ["OCR 文字和间距可能有误，请逐行核对。"]
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError,
                AttributeError, OverflowError):
            continue
    return [], ["本地 OCR 不可用或语言包缺失，文字保留为像素。可检查 Windows OCR 语言包或 Tesseract。"]
