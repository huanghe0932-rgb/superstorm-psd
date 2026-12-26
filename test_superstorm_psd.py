import codecs
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import photoshopapi as ps
from PIL import Image
from psd_tools import PSDImage

from superstorm_psd import batch, build, inspect_psd, scan_fonts, write_font_csv


class ExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.scene = self.root / "template.json"
        self.out = self.root / "out.psd"
        self.png = self.out.with_suffix(".png")
        self.jobs = self.root / "jobs.json"
        self.spec = {
            "width": 320, "height": 150,
            "variables": {"label": "Letterpress", "pic": "red.png"},
            "layers": [
                {"name":"Base", "type":"solid", "color":"#123456"},
                {"name":"Photo", "type":"image", "x":12, "y":10, "width":41,
                 "height":41, "path":"${pic}", "fit":"cover"},
                {"name":"标题", "type":"text", "text":"${label}", "size":24,
                 "font":"ArialMT", "color":"#D17735", "x":27, "y":58}
            ]}
        for color in ("red", "blue"):
            Image.new("RGB", (28, 46), color).save(self.root / (color + ".png"))
        self.save()

    def save(self):
        self.scene.write_text(json.dumps(self.spec), encoding="utf-8")

    def test_text_descriptors_and_visible_channels(self):
        value = "June (4)\n初夏"
        info = build(self.scene, self.out, {"label":value})
        psd = PSDImage.open(self.out)
        self.assertEqual((info["width"], info["height"]), (320,150))
        self.assertEqual([r["name"] for r in info["layers"]], ["Base","Photo","标题"])
        self.assertEqual([l.kind for l in psd], ["pixel","pixel","type"])
        self.assertEqual(psd[1].bbox, (12,10,53,51))
        self.assertEqual(psd[2].text.replace("\r","\n"), value)
        self.assertIn("Editor", psd[2].engine_dict)
        self.assertTrue(psd[2].topil().getbbox())
        loaded = ps.LayeredFile_8bit.read(self.out)
        self.assertEqual(loaded.layers[0].text.replace("\r","\n"), value)
        with Image.open(self.png) as preview:
            self.assertEqual(psd.topil().tobytes(), preview.convert("RGB").tobytes())
            self.assertEqual(preview.getpixel((220,25)), (18,52,86,255))

    def test_layer_opacity(self):
        build(self.scene, self.out)
        for layer in PSDImage.open(self.out):
            self.assertEqual(layer.opacity, 255)
            self.assertEqual(layer.fill_opacity, 255)
            self.assertTrue(layer.visible)

    def test_batch_changes_images_and_text(self):
        self.jobs.write_text(json.dumps([
            {"name":"a"}, {"name":"b", "variables":{"label":"Ice", "pic":"blue.png"}}]))
        info = batch(self.scene, self.jobs, self.root)
        self.assertEqual(info["a"]["layers"][2]["text"], "Letterpress")
        self.assertEqual(inspect_psd(self.root/"b.psd")["layers"][2]["text"], "Ice")
        for stem, expected in (("a",(255,0,0)),("b",(0,0,255))):
            actual = PSDImage.open(self.root/(stem+".psd")).topil()
            self.assertEqual(actual.getpixel((39,30)), expected)

    def test_transparent_background(self):
        self.spec["layers"] = self.spec["layers"][1:]
        self.save()
        build(self.scene,self.out)
        self.assertEqual(PSDImage.open(self.out).topil().getpixel((0,0))[3],0)

    def test_protect_psd(self):
        self.out.write_bytes(b"protected")
        with self.assertRaises(FileExistsError):
            build(self.scene, self.out)
        self.assertEqual(self.out.read_bytes(), b"protected")
        self.assertFalse(self.png.exists())

    def test_protect_png(self):
        self.png.write_bytes(b"protected")
        with self.assertRaises(FileExistsError):
            build(self.scene, self.out)
        self.assertEqual(self.png.read_bytes(), b"protected")
        self.assertFalse(self.out.exists())

    def test_reject_paths(self):
        for bad in ("../red.png", str(self.root/"red.png"), "https://example.invalid/test.png"):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                build(self.scene,self.out, {"pic":bad})
        self.assertFalse(self.out.exists())

    def test_reject_conflicting_or_escaping_jobs(self):
        for name in ("../outside", "A", "CON"):
            self.jobs.write_text(json.dumps([{"name":"a"},{"name":name}]))
            with self.assertRaises(ValueError):
                batch(self.scene,self.jobs,self.root)
        self.assertFalse((self.root/"a.psd").exists())

    def test_reject_duplicate_names(self):
        self.spec["layers"][1]["name"]="Base"
        self.save()
        with self.assertRaises(ValueError):
            build(self.scene,self.out)

    def test_reject_excessive_canvas(self):
        self.spec["width"]=95000
        self.save()
        with self.assertRaises(ValueError):
            build(self.scene,self.out)

    def test_unknown_variable(self):
        self.spec["layers"][2]["text"] = "${undeclared}"
        self.save()
        with self.assertRaises(ValueError):
            build(self.scene,self.out)

    def test_cli_json(self):
        cli = Path(__file__).with_name("superstorm_psd.py")
        result = subprocess.run([sys.executable,"-B",cli,"build",self.scene,self.out,
                                 "--set","label=Two rows"],capture_output=True,check=True)
        self.assertEqual(json.loads(result.stdout)["layers"][2]["text"], "Two rows")

    def test_fonts_cli_and_csv(self):
        build(self.scene, self.out, {"label":"=1+1"})
        original = self.out.read_bytes()
        csv_path = self.root / "report.csv"
        cli = Path(__file__).with_name("superstorm_psd.py")
        result = subprocess.run([sys.executable, "-B", cli, "fonts", self.out, self.root,
                                 "-o", csv_path], capture_output=True, check=True)
        report = json.loads(result.stdout)
        self.assertEqual(report["files"], 1)
        self.assertEqual(report["fonts"], ["ArialMT"])
        self.assertEqual(report["warnings"], [])
        self.assertEqual(report["rows"], [{"file":self.out.name, "layer":"标题",
                                           "text":"=1+1", "font":"ArialMT"}])
        before = csv_path.read_bytes()
        self.assertTrue(before.startswith(codecs.BOM_UTF8))
        with csv_path.open(encoding="utf-8-sig", newline="") as stream:
            self.assertEqual(next(csv.DictReader(stream))["示例文案"], "'=1+1")
        with self.assertRaises(FileExistsError):
            write_font_csv(report, csv_path)
        with self.assertRaises(ValueError):
            write_font_csv(report, self.out)
        self.assertEqual(csv_path.read_bytes(), before)
        self.assertEqual(self.out.read_bytes(), original)

    def test_font_scan_private_names_and_warnings(self):
        with self.assertRaises(ValueError):
            scan_fonts(self.root)
        build(self.scene, self.out)
        folder = self.root / "private_subdirectory"
        folder.mkdir()
        (folder / self.out.name).write_bytes(b"bad file")
        PSDImage.new("RGB", (10, 10)).save(folder / "empty.PSD")
        report = scan_fonts(self.root)
        self.assertEqual(report["files"], 3)
        self.assertEqual(report["fonts"], ["ArialMT"])
        self.assertEqual(len(report["warnings"]), 2)
        self.assertIn("out (2).psd", report["warnings"][1])
        self.assertNotIn(folder.name, json.dumps(report))
        self.assertNotIn(self.root.name, json.dumps(report))

    def test_group_mixed_styles_and_smart_object(self):
        # Minimal decoded Photoshop records, including a surrogate pair and an unused font.
        doc = SimpleNamespace()
        group = SimpleNamespace(name="Group", parent=doc)
        obj = SimpleNamespace(name="Object", kind="smartobject", parent=doc)
        layer = SimpleNamespace(name="Heading", kind="type", parent=group,
            resource_dict={"FontSet":[{"Name":SimpleNamespace(value=f)}
                                      for f in ["One","Two","AdobeInvisFont","Unused"]]},
            engine_dict={"Editor":{"Text":SimpleNamespace(value="A😀文字  B\r")},
                         "StyleRun":{"RunLengthArray":[3,2,2,1,1],
                                     "RunArray":[{"StyleSheet":{"StyleSheetData":{"Font":i}}}
                                                 for i in [0,1,3,2,2]]}})
        broken = SimpleNamespace(name="Broken", kind="type", parent=doc, engine_dict={})
        doc.descendants = lambda: iter([layer, obj, broken])
        self.out.touch()
        with patch("psd_fonts.PSDImage.open", return_value=doc):
            report = scan_fonts(self.out)
        self.assertEqual(report["fonts"], ["One","Two"])
        self.assertEqual([row["text"] for row in report["rows"]], ["A😀","文字"])
        self.assertEqual(report["rows"][0]["layer"], "Group / Heading")
        self.assertEqual(len(report["warnings"]), 3)

    def test_csv_sanitizes_every_column(self):
        path = self.root / "test.csv"
        write_font_csv({"rows":[{"file":" +abc", "layer":"@x", "text":"\t=1", "font":"-1"}],
                        "warnings":["\u200b=1"]}, path)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            _, row, warning = csv.reader(stream)
        self.assertTrue(all(value.startswith("'") for value in row[:4] + warning[-1:]))


if __name__ == "__main__":
    unittest.main()
