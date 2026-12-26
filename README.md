# Superstorm PSD · 可编辑文字的 PSD 生成器与字体清单

[**直接下载花市海报 PSD · 1.45 MB**](https://huanghe0932-rgb.github.io/superstorm-psd/bloom.psd) · [三款模板预览 / Gallery](https://huanghe0932-rgb.github.io/superstorm-psd/) · [查看字体清单 CSV](https://huanghe0932-rgb.github.io/superstorm-psd/fonts.csv)

<a href="https://huanghe0932-rgb.github.io/superstorm-psd/bloom.psd"><img src="docs/bloom.png" width="196" align="right" alt="Bloom 花市海报，点击下载可编辑 PSD"></a>

**试着把花市改到下周。** 打开 Bloom，双击 `Date` 图层的 T 图标，把 `04 / 18` 改成 `04 / 25`。标题、地点和时间各有自己的文字层，可以单独改。海报共 12 层，其中 7 层是可编辑文字。

**Try the sample.** [Download Bloom](https://huanghe0932-rgb.github.io/superstorm-psd/bloom.psd) and edit the Date layer. To generate your own variants, use the [JSON layout](templates/bloom.json). The PSD keeps seven editable text layers. Fonts are not bundled.

<br clear="right">

[**Windows x64 免安装版**](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.3.0/Superstorm-PSD-0.3.0-windows-x64.zip) · [**免费分层 PSD 模板包**](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.3.0/Superstorm-PSD-Templates-0.3.0.zip) · [Editable sample PSD](https://github.com/huanghe0932-rgb/superstorm-psd/releases/download/v0.1.0/tide.psd) · [MCP](MCP.md) · [Codex skill](SKILL.md) · [MIT](LICENSE)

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
