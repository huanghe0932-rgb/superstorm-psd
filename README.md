# Superstorm PSD · AI 图片拆层与可编辑 PSD

[**下载 Windows 免安装版**](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.4.2/Superstorm-PSD-0.4.2-windows-x64.zip)　[**在线逐层查看**](https://huanghe0932-rgb.github.io/superstorm-psd/#split)　[**下载四层示例 PSD**](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.4.0/LUMA-layers.psd)　[原图 PNG](docs/split-input.png)

**AI 海报只剩一张 PNG，还能单独改标题、挪商品吗？** 打开示例 PSD，双击文字层修改 LUMA，或只移动台灯。下面的动图使用导出的真实图层和 Photoshop 改稿结果。

[![AI 海报拆层演示 · One PNG to four editable PSD layers](docs/split-demo.gif)](https://huanghe0932-rgb.github.io/superstorm-psd/#split)

[Try the interactive demo in English](https://huanghe0932-rgb.github.io/superstorm-psd/?lang=en#split) · [原图](docs/split-input.png) · [补全背景](docs/split-bg.png) · [Photoshop 改稿](docs/split-after.png)

示例经 Photoshop 2024 验证。把 LUMA 改成 NOVA，“柔光台灯”改成“暖光台灯”，台灯右移 72 像素，另存并重新打开后四层仍可编辑。

**Turn a PNG, JPEG or WebP into an editable Photoshop document.** Open **Split** to review local OCR, inspect the cutout and background, then export a new PSD and PNG. The example above started as one AI-generated image. Windows OCR and U²-NetP recovered two editable type layers and one movable lamp over a reconstructed background. All four layers survived a Photoshop 2024 edit and reopen test.

## 从一张图开始 · Image to PSD

1. 解压整个 Windows x64 压缩包，运行 `Superstorm-PSD.exe`，点击 **图片拆层**。要使用 AI 主体分离，先点 **获取 AI 模型**，确认一次约 4.6 MB 的下载。已有模型可点 **选择本地**。
2. 点击 **试用示例** 或 **打开图片**。查看主体、背景和 OCR 结果。获取模型或改变设置后点 **重新分析**。在输入框里改错字，清空某行可让它保留为像素。
3. 点击 **导出分层 PSD + PNG**，选一个新文件名。在 Photoshop 里双击 T 图标继续改字。导出不需要安装 Photoshop，已有的 PSD 和 PNG 不会被覆盖。

识别和导出都在本机进行。模型不会随图片自动下载。文字识别优先用 Windows 的本地语言包，识别简体中文请安装中文 OCR。没有可用的文字引擎时会保留像素文字。无模型可处理简单底色和透明图。

**处理边界**　适合文字清晰、主体突出的海报和商品图。相邻或遮挡物可能合并为一层，主体是可移动的像素图层。遮挡区域由周围颜色估算，发丝、阴影、复杂纹理和透明材质需要检查。初始文字预览使用源图字形，改字时按近似字体重新排版。复杂、倾斜或低对比度文字可能漏识别。最多处理 40 行、12 个主体和 1800 万像素，不保证复原设计源文件。

### 从 ComfyUI 导出的 PNG 开始 · After ComfyUI

把工作流的最终图片保存为 PNG，在 Superstorm PSD 中打开这张图片。无需添加节点或上传工作流。导出后可以单独修改识别到的标题、调整主体位置。此工具只处理最终图像，无法还原节点、生成步骤或原始设计图层。

Save the final image as a PNG in ComfyUI, then open the file in **Split**. Superstorm PSD runs as a separate local app. It works from pixels and does not need your workflow JSON. With the [Python setup](#run-from-source--源码版首次导出), try the same handoff from a shell.

```sh
python superstorm_psd.py split "ComfyUI_00001_.png" "poster.psd"
```

如果这次改稿帮你省了时间，欢迎点仓库右上角的 **Star** 收藏项目。遇到拆层问题也可以[提交反馈](https://github.com/huanghe0932-rgb/superstorm-psd/issues)，请勿上传客户原图或含工作流信息的私有素材。

导出成功后可选「去 GitHub 点 Star」打开仓库，或点「暂时跳过」。两种选择都不会影响文件，当前窗口之后不再提示。应用不会自动点星。

If it helped, a GitHub **Star** is welcome. Download, editing and export work without one. Skip the invitation to hide it for the rest of the current editor window.

### Local processing and model setup

Use the [source setup](#run-from-source--源码版首次导出) below or the unsigned Windows ZIP. Processing is local. The example uses a separate, optional [U²-NetP](https://github.com/xuebinqin/U-2-Net) model. The button or explicit install command retrieves the [rembg ONNX release](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx). No model weights or fonts are bundled. Only the pinned file is accepted (SHA-256 `309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8`). For offline setup put it beside the executable in `models/u2netp.onnx` or in `~/.u2net/u2netp.onnx`.

```sh
# Optional, explicitly downloads just the model
python superstorm_psd.py install-model
python superstorm_psd.py split docs/split-input.png out/lamp.psd
python superstorm_psd.py split docs/split-input.png out/revised.psd --set "1=NOVA"
python superstorm_psd.py inspect out/revised.psd
```

Use `--flat` for simple artwork without model inference, `--model PATH` for a local copy, or `--no-ocr` to skip OCR. The fallback OCR engine is Tesseract on PATH with installed language data. Use `--language en` or `--language zh` to select one language. With no OCR, a horizontal text box can be supplied via `--regions boxes.json` in upright source pixels. For example, these are the two boxes recognized on the bundled poster.

```json
[
  {"text":"LUMA","x":160,"y":96,"width":808,"height":192},
  {"text":"柔光台灯","x":359,"y":338,"width":410,"height":84}
]
```

Check the reported method and warnings. The model detects salient subjects. Touching objects may stay together. Fills are estimates, and type uses a substitute font on edit. Low contrast or rotated lettering may remain raster. Use a still image up to 128 MiB and 18 MP, 16–8192 pixels per side. The LUMA lamp is a synthetic demonstration created with OpenAI image generation. The before/after example uses the actual exported layers.

## 模板与批量生成 · Templates and batch export

[**直接下载花市海报 PSD · 1.45 MB**](https://huanghe0932-rgb.github.io/superstorm-psd/bloom.psd) · [三款模板预览 / Gallery](https://huanghe0932-rgb.github.io/superstorm-psd/) · [查看字体清单 CSV](https://huanghe0932-rgb.github.io/superstorm-psd/fonts.csv)

<a href="https://huanghe0932-rgb.github.io/superstorm-psd/bloom.psd"><img src="docs/bloom.png" width="196" align="right" alt="Bloom 花市海报，点击下载可编辑 PSD"></a>

**试着把花市改到下周。** 打开 Bloom，双击 `Date` 图层的 T 图标，把 `04 / 18` 改成 `04 / 25`。标题、地点和时间各有自己的文字层，可以单独改。海报共 12 层，其中 7 层是可编辑文字。

**Try the sample.** [Download Bloom](https://huanghe0932-rgb.github.io/superstorm-psd/bloom.psd) and edit the Date layer. To generate your own variants, use the [JSON layout](templates/bloom.json). The PSD keeps seven editable text layers. Fonts are not bundled.

<br clear="right">

[**Windows x64 免安装版**](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.4.2/Superstorm-PSD-0.4.2-windows-x64.zip) · [**免费分层 PSD 模板包**](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.3.0/Superstorm-PSD-Templates-0.3.0.zip) · [Editable sample PSD](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.1.0/tide.psd) · [MCP](MCP.md) · [Codex skill](SKILL.md) · [MIT](LICENSE)

**可编辑文字 PSD 生成器**　下载 Windows 版并完整解压，打开 **Superstorm-PSD.exe**，选一款模板，改标题，导出 PSD 和 PNG。已有 Photoshop 的用户也可直接下载模板包，在文字图层上改字。[查看新模板](templates/)

Extract the entire unsigned Windows ZIP and open **Superstorm-PSD.exe**. Choose a preset, edit the fields and export to a new filename. No Python installation is required for this build.

Build layered PSDs locally from a JSON layout. Change a title, swap a photo or export a series in one batch. The text stays in native type layers, with an accompanying PNG for quick review.

用一份 JSON 模板批量替换文案、颜色和图片，导出分层 PSD 和配套 PNG。文字保留为原生文字层，图片和色块各自独立。生成过程在本机完成，无需启动 Photoshop。

| [TIDE · 01](demo/print.json) | [ECHO · 02](demo/editions.json) |
| --- | --- |
| ![TIDE, the first edition](demo/tide.png) | ![ECHO, the second edition](demo/echo.png) |

**Try a second edit.** Open [TIDE](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.1.0/tide.psd), select the Title layer, type WAVE, save a copy and reopen it. This worked in Photoshop 2024 on Windows with Arial installed. TIDE has 12 layers, including five native type layers. [Tell us how it opens in your editor](https://github.com/huanghe0932-rgb/superstorm-psd/issues/new?template=bug.md).

下载 [TIDE 示例](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.1.0/tide.psd)，选中 Title 文字层，把 TIDE 改成 WAVE，另存副本再打开。已在 Windows 的 Photoshop 2024 中实测。两张图共用一份模板，只改标题和期号。

## PSD 字体清单 · PSD font inventory

交接设计稿前，打开 Windows 版的「字体清单」，多选 PSD 或选择一个文件夹。扫描会遍历子目录和图层组。可以复制去重后的字体名，也可以导出文件名、图层路径、文字片段、PostScript 字体名和提示。[下载三款模板的示例 CSV](https://huanghe0932-rgb.github.io/superstorm-psd/fonts.csv)

清单包含图层里的实际文案，分享前请检查。工具只读源文件，跳过智能对象内部内容。请查看提示并另外核对本机字体和商用授权。

Choose **Fonts** to inspect existing PSDs locally. Copy unique PostScript names or export a UTF-8 CSV with one row per resolved text style run. Check the warnings for smart objects or unreadable text. The report includes document text. Font installation and license checks are separate.

## Run from source · 源码版首次导出

Use Python 3.11 x64 on Windows. From this folder, run these commands once. The desktop interface requires Tk. The CLI works without it.

建议使用 Windows 64 位 Python 3.11。在解压后的目录执行以下命令。安装依赖后，可双击 `Start.cmd`。在桌面窗口中修改示例文案，选择「导出」，保存到新文件名。

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\Start.cmd
```

To build your own Windows ZIP in this environment, install `pyinstaller==6.22.3` and run `python build_windows.py` with the virtual environment active. The bundled app runs `--self-test` on all four presets before archiving.

## Command line · 命令行

Use the environment's Python. The CLI prints a JSON report. The batch example generates two PSD and PNG pairs. Use fresh output names when running again.

以下命令使用虚拟环境中的 Python。单张导出后可核对画布、图层名称和文字。批量示例会生成两组作品。已有 PSD 或 PNG 时程序会拒绝覆盖。

```powershell
$python = ".\.venv\Scripts\python.exe"
& $python superstorm_psd.py batch demo/print.json demo/editions.json out/harbor
& $python superstorm_psd.py build examples/card.json out/card.psd --set "title=Ink Studio"
& $python superstorm_psd.py inspect out/card.psd
& $python superstorm_psd.py fonts out/card.psd
& $python superstorm_psd.py fonts out -o fonts.csv
& $python superstorm_psd.py batch examples/card.json examples/jobs.json out/series
& $python -m unittest -v test_superstorm_psd
```

## Templates · 自定义模板

Start with [card.json](examples/card.json) and [jobs.json](examples/jobs.json). The list runs from the bottom layer to the top. Coordinates start at the upper left. Every layer needs a unique name. Substitute variables in text, color, font or image path with `${key}`.

从下到上排列图层。左上角为坐标原点，尺寸以整数像素表示。每个图层名称唯一。使用 `${key}` 替换文字、颜色、字体名或图片相对路径。下面的图片示例需要你在模板同目录准备一张 `item.png`。

```json
{
  "width": 800,
  "height": 480,
  "variables": {"photo": "item.png", "title": "Field notes"},
  "layers": [
    {"name": "Paper", "type": "solid", "color": "#F9F6ED"},
    {"name": "Image", "type": "image", "path": "${photo}", "fit": "cover",
     "x": 32, "y": 32, "width": 320, "height": 416},
    {"name": "Headline", "type": "text", "text": "${title}", "font": "Arial-BoldMT",
     "x": 388, "y": 190, "size": 58, "color": "#18282F"}
  ]
}
```

- Use an installed PostScript font name. Keep enough space for edited text. The PNG uses local preview fonts, so spacing and line breaks may vary in Photoshop. Check warnings and the actual document before delivery.
- Use local PNG, JPEG or WebP files inside the template directory. Choose `contain` for a centered fit or `cover` for a center crop. Solid colors use `#RRGGBB`.
- Up to 18 MP per canvas, 8192 px per side, 100 layers and 80 MP total layer area. Each completed batch output is kept if a later job fails.
- 导出前请确认字体已安装。中文可试用 `MicrosoftYaHei`。预览可能使用替代字体，交付前请在目标软件中检查换行和字距。图片须置于模板目录内，`contain` 保持全图，`cover` 居中裁切。批量任务中，后续任务失败时已完成的文件仍会保留。

## Python and agent tools · Python 与智能体

```python
from superstorm_psd import build, inspect_psd, batch

info = build("examples/card.json", "out/studio.psd", {"title": "Studio 08"})
print(info["warnings"])
print(inspect_psd("out/studio.psd")["layers"])
```

[Agent instructions](SKILL.md) · [Optional local MCP server](MCP.md)

The exporter uses PhotoshopAPI to write type descriptors, Pillow and NumPy for pixels, and psd-tools to add text preview channels and verify dimensions, layer order, names, types and text. The inspector lists top-level layers. This version builds new documents and supports a flat stack of text and pixel layers. The source code uses the [MIT license](LICENSE). Supply your own licensed fonts and images.

程序会回读新文件，核对画布、图层顺序、名称、类型和文字。`inspect` 列出顶层图层，`fonts` 会深入图层组读取文字样式。字体和图片由使用者自行准备。

For timed bilingual text, see [Superstorm Subtitle](https://github.com/huanghe0932-rgb/superstorm-subtitle). Both projects were developed with Codex assistance.
