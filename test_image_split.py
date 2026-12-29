"""Exercise the complete splitter without network, installed OCR packs, or Photoshop."""
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw
from psd_tools import PSDImage

import image_split as split
import model_setup


class SplitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/"示例.png"
        self.out = self.root/"layers.psd"
        self.rgb = Image.new("RGB", (403, 281), "white")
        draw = ImageDraw.Draw(self.rgb)
        draw.ellipse((106, 95, 288, 247), fill="tomato")
        draw.text((20, 24), "SALE", fill="black", font_size=34)
        self.region = dict(text="SALE", x=17, y=22, width=103, height=40)
        self.rgb.save(self.source)

    def test_round_trip_layers_and_background(self):
        with patch("image_split.recognize", return_value=([self.region], [])):
            report = split.split_image(self.source, self.out, mode="flat")
        self.assertEqual((report["objects"], report["editable_text"]), (1, 1))
        doc = PSDImage.open(self.out)
        self.assertEqual([a.kind for a in doc], ["pixel", "pixel", "type"])
        self.assertEqual(doc[2].text, "SALE")
        self.assertEqual(doc[0].topil().getpixel((210, 160))[:3], (255,)*3)
        self.assertEqual(doc[0].topil().convert("RGB").getextrema(), ((255, 255),)*3)
        composite = Image.new("RGBA", doc.size)
        for item in doc:
            composite.alpha_composite(item.topil(), (item.left, item.top))
        self.assertIsNone(ImageChops.difference(composite.convert("RGB"), self.rgb).getbbox())

    def test_correction_is_literal_and_blank_keeps_pixels(self):
        plan = split.analyze_image(self.source, mode="flat", regions=[self.region])
        plan.texts[0]["text"] = "$" + "{draft}"
        split.export_split(plan, self.out)
        self.assertEqual(PSDImage.open(self.out)[-1].text, plan.texts[0]["text"])
        plan.texts[0]["text"] = ""
        pixel = self.root/"pixel.psd"
        self.assertEqual(split.export_split(plan, pixel)["editable_text"], 0)
        self.assertEqual(PSDImage.open(pixel)[-1].kind, "pixel")
        with Image.open(pixel.with_suffix(".png")) as preview:
            self.assertIsNone(ImageChops.difference(self.rgb, preview.convert("RGB")).getbbox())

    def test_does_not_lift_adjacent_graphic(self):
        self.rgb.paste("red", (121, 25, 172, 61))
        row = split._lettering(self.rgb.convert("RGBA"), self.region)
        x, y, tile = row["patch"]
        self.assertEqual(tile.getpixel((121-x, 40-y))[3], 0)

    def test_single_transparent_pixel_preserves_flat_split(self):
        source = self.rgb.convert("RGBA")
        source.putpixel((0, 0), (255, 255, 255, 0))
        source.save(self.source)
        plan = split.analyze_image(self.source, mode="flat", regions=[self.region])
        self.assertEqual(plan.method, "flat")
        self.assertEqual(len(plan.objects), 1)
        self.assertEqual(plan.background.getpixel((0, 0))[3], 0)
        source.putalpha(250)
        self.assertIsNone(split._lettering(source, self.region))

    def test_refuses_existing_file_before_ocr(self):
        original = self.source.read_bytes()
        with patch("image_split.recognize", side_effect=AssertionError):
            with self.assertRaises(FileExistsError):
                split.split_image(self.source, self.source.with_suffix(".psd"))
            self.out.write_bytes(b"keep")
            with self.assertRaises(FileExistsError):
                split.split_image(self.source, self.out)
        self.assertEqual(self.out.read_bytes(), b"keep")
        self.assertEqual(self.source.read_bytes(), original)

    def test_empty_result_and_invalid_rectangles(self):
        for regions in ([{}], [self.region]*2, [dict(self.region, x=-1)], ["text"]):
            with self.assertRaises(ValueError):
                split.split_image(self.source, self.out, mode="flat", regions=regions)
        for bad in ["3=bad", "0=bad", "broken"]:
            with self.assertRaises(ValueError):
                split.split_image(self.source, self.out, mode="flat",
                                  regions=[self.region], corrections=[bad])
        Image.new("RGB", (100,80), "white").save(self.source)
        with self.assertRaises(ValueError):
            split.split_image(self.source, self.out, ocr=False, mode="flat")
        self.assertFalse(self.out.exists())

    def test_cli_explicit_regions_and_json_stdout(self):
        boxes = self.root/"boxes.json"
        boxes.write_text(json.dumps([self.region]), encoding="utf-8")
        args = [sys.executable, "superstorm_psd.py", "split", str(self.source),
                str(self.out), "--flat", "--regions", str(boxes), "--set", "1=OPEN"]
        result = subprocess.run(args, capture_output=True, check=True, timeout=40)
        self.assertEqual(json.loads(result.stdout)["layers"][-1]["text"], "OPEN")

    def test_pinned_download_rejects_bad_bytes_and_existing_paths(self):
        with patch("model_setup.Path.home", return_value=self.root), \
                patch("model_setup.urllib.request.build_opener") as factory:
            factory.return_value.open.return_value = io.BytesIO(b"not a model")
            with self.assertRaises(ValueError):
                model_setup.install_model()
            model = self.root/".u2net"/"u2netp.onnx"
            self.assertFalse(model.exists())
            model.parent.mkdir()
            model.write_bytes(b"preserve")
            with self.assertRaises(ValueError):
                model_setup.install_model()
            self.assertEqual(model.read_bytes(), b"preserve")
            factory.return_value.open.assert_called_once()


if __name__ == "__main__":
    unittest.main()
