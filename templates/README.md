# Three editable PSD templates · 三款分层 PSD 模板

| [Orbit · 唱片封面](orbit.json) | [Bloom · 花市海报](bloom.json) | [Citrus · 饮品促销横幅](citrus.json) |
| --- | --- | --- |
| ![Orbit, a moon encircled by luminous filaments](orbit.png) | ![Bloom, a spring market poster with illustrated poppies](bloom.png) | ![Citrus, a juice special with an orange and a lime](citrus.png) |
| 1440 × 1440 · 5 文字层 | 1080 × 1350 · 7 文字层 | 1600 × 900 · 6 文字层 |

## 直接改字

从 [GitHub Releases](https://github.com/huanghe0932-rgb/superstorm-psd/releases/latest) 下载模板包。解压后用 Photoshop 打开 PSD，在图层面板中双击 `Title` 的 T 图标。在 Orbit 里试试把标题改成 Luna，在 Bloom 里改成 Flora，在 Citrus 里改成 Lime。另存副本，重新打开检查排版。以上三次改字已在 Windows 的 Photoshop 2024 中验证。

需要生成多个版本时，在 Superstorm PSD 选择同名 JSON 模板，修改左侧字段，导出到新文件名。请保持 `assets/` 和三个 JSON 在同一目录。标题较长时可在 JSON 的 `Title` 图层调小 `size`。中文文案请把对应文字层的 `font` 改为本机已安装的中文字体 PostScript 名，例如 `MicrosoftYaHei`，并在 Photoshop 里复核字距和换行。

## Edit or regenerate

Open a PSD from the [release](https://github.com/huanghe0932-rgb/superstorm-psd/releases/latest) in Photoshop. Double-click the T icon on the **Title** layer, change the text and save a copy. All three files have 12 layers. Each illustration uses separate pixel layers. For example, hide **Poppy** in Bloom or **Lime** in Citrus to replace just that element. All visible copy uses native type layers.

To regenerate a layout, open its JSON in Superstorm PSD. Keep the `assets/` folder next to the JSON files. Alternatively, run these commands from the repository root with the project dependencies installed. Choose fresh output names each time.

```powershell
python superstorm_psd.py build templates/orbit.json out/luna.psd --set "title=Luna"
python superstorm_psd.py build templates/bloom.json out/flora.psd --set "title=Flora" --set "date=05 / 09"
python superstorm_psd.py build templates/citrus.json out/lime.psd --set "title=Lime" --set "offer=15% OFF"
```

The templates use Arial, Georgia and Courier New. Fonts are not bundled. Short headlines fit best. Check spacing and line breaks after any font change. These RGB designs are intended for screens. The names, events and offers are examples. The illustrations were generated programmatically for this project. The [MIT license](https://github.com/huanghe0932-rgb/superstorm-psd/blob/main/LICENSE) covers the templates and original artwork.

示例使用 Arial、Georgia、Courier New，下载包不含字体。插画由程序绘制，文字可逐层编辑。模板和原创图形采用 MIT 许可。画布为屏幕用 RGB，日期、场地和优惠内容均为虚构示例，请按实际情况替换。
