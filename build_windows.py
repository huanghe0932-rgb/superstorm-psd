"""Build a portable Windows folder with PyInstaller 6.22.3 in a clean venv."""
import importlib.metadata as metadata
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
APP = "Superstorm-PSD"
VERSION = "0.4.2"
DATA = ["demo", "templates", "examples"]
DEPS = ["numpy", "Pillow", "PhotoshopAPI", "psd-tools", "attrs", "typing_extensions",
        "pyinstaller", "opencv-python-headless"]
OUT = ROOT/"dist"/APP


def notices():
    target = OUT/"ThirdParty"
    target.mkdir(exist_ok=True)
    prefix = Path(sys.base_prefix)
    shutil.copyfile(prefix/"LICENSE.txt", target/"Python.txt")
    for path in (prefix/"tcl").glob("*/license.terms"):
        shutil.copyfile(path, target/(path.parent.name+".txt"))
    for package in DEPS:
        dist = metadata.distribution(package)
        for relative in dist.files or ():
            if ".dist-info/" not in relative.as_posix():
                continue
            if not any(q in relative.name.lower() for q in ("license", "copying", "notice")):
                continue
            file = target/package/Path(*relative.parts[1:])
            file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dist.locate_file(relative), file)


def main():
    if sys.platform != "win32" or sys.maxsize < 2**32:
        raise SystemExit("Use 64-bit Windows and 64-bit Python 3.11.")
    os.chdir(ROOT)
    if OUT.exists():
        raise SystemExit(f"Move the existing build first: {OUT}")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir",
                    "--windowed", "--noupx", "--log-level=WARN", "--name", APP,
                    "--specpath", str(ROOT/"build"), "--collect-submodules=psd_tools",
                    "--hidden-import=numpy.core.multiarray",
                    "--hidden-import=numpy.core._multiarray_umath", "app.py"], check=True)
    for directory in DATA:
        shutil.copytree(ROOT/directory, OUT/directory,
                        ignore=shutil.ignore_patterns("*.psd", "__pycache__", ".*", "Thumbs.db"))
    shutil.copyfile(ROOT/"LICENSE", OUT/"LICENSE.txt")
    shutil.copyfile(ROOT/"docs"/"split-input.png", OUT/"demo"/"split-input.png")
    shutil.copyfile(ROOT/"README.md", OUT/"README.md")
    (OUT/"docs").mkdir()
    for asset in ("split-demo.gif", "split-input.png", "split-bg.png", "split-after.png"):
        shutil.copyfile(ROOT/"docs"/asset, OUT/"docs"/asset)
    (OUT/"START-HERE.txt").write_text(
        f"{APP} {VERSION}  |  Windows x64\n\n"
        f"请先解压整个文件夹，双击 {APP}.exe。请保留 _internal 文件夹。\n"
        "点「图片拆层」→「试用示例」。校对文字并检查主体和背景，再导出到新文件。\n"
        "复杂背景可选「获取 AI 模型」下载 4.6 MB U²-NetP。图片在本机处理。\n"
        "识字需要本地 OCR 语言包。编辑字体、边缘和补全背景可能需要调整。\n"
        "选择模板，修改左侧内容，导出到新文件名，得到 PSD 和 PNG。\n"
        "查看已有 PSD 用了哪些字体，点「字体清单」，选择 PSD 或文件夹。\n"
        "清单包含文字层文案，请先检查再转发。\n\n"
        f"Extract the full folder first. Run {APP}.exe and keep _internal beside it.\n"
        "Use Split for PNG, JPEG and WebP. Check the subject and OCR before exporting.\n"
        "Open Fonts to inventory type layers. The CSV includes the layer text.\n"
        "https://github.com/huanghe0932-rgb/superstorm-psd\n", encoding="utf-8-sig")
    notices()
    subprocess.run([str(OUT/(APP+".exe")), "--self-test"], cwd=OUT, check=True, timeout=100)
    archive = OUT.parent/f"{APP}-{VERSION}-windows-x64.zip"
    with zipfile.ZipFile(archive, "x", zipfile.ZIP_DEFLATED, compresslevel=8) as dest:
        for path in sorted(OUT.rglob("*")):
            if path.is_file():
                dest.write(path, path.relative_to(OUT.parent))
    print(archive.name, archive.stat().st_size)


if __name__ == "__main__":
    main()
