import io
import subprocess
import unittest
from unittest.mock import patch

from PIL import Image

import split_ocr as ocr


def word(text, x, y=0, w=10, h=10):
    return dict(text=text, x=x, y=y, w=w, h=h)


def run(tag, *lines):
    return dict(tag=tag, lines=[dict(words=group) for group in lines])


class OCRTests(unittest.TestCase):
    def test_groups_words_but_splits_columns(self):
        data = run("zh-Hans-CN", [word("海", 0), word("报", 12),
                                   word("Ju", 27), word("ne", 38), word("SALE", 80, w=20)])
        result = ocr._lines([data], (200, 80), (100, 40))
        self.assertEqual(result, [
            dict(x=0, y=0, width=96, height=20, text="海报 June"),
            dict(x=160, y=0, width=40, height=20, text="SALE"),
        ])

    def test_two_language_passes_do_not_duplicate_text(self):
        zh = run("zh-Hans-CN", [word("夏日", 0)], [word("B1oom", 1, 30)])
        en = run("en-US", [word("XD", 1)], [word("Bloom", 0, 30)])
        for runs in ([zh, en], [en, zh]):
            rows = ocr._lines(runs, (100, 60), (100, 60))
            self.assertEqual([r["text"] for r in rows], ["夏日", "Bloom"])

    def test_clip_to_canvas_and_ignore_invalid_boxes(self):
        sample = run("en", [word("X", 103)], [word("?", 20)],
                     [word("Bad", 2, w=-5)], [word("O\x00K", -1, 53)])
        self.assertEqual(ocr._lines([sample], (100, 60), (100, 60)),
                         [dict(x=0, y=53, width=9, height=7, text="OK")])

    def test_tesseract_lines_and_low_confidence(self):
        rows = ("5\t1\t1\t1\t1\t1\t10\t27\t35\t12\t85.9\tOPEN\n"
                "5\t1\t1\t1\t1\t2\t50\t27\t10\t12\t83.7\t10\n"
                "5\t1\t1\t1\t2\t1\t10\t62\t30\t12\t3.1\tJunk\n")
        with patch.object(ocr, "_tesseract_path", return_value="tesseract"), \
                patch.object(ocr, "_run", side_effect=["eng\nchi_sim\n", rows]) as call:
            runs = ocr._tesseract(b"PNG", "auto")
            self.assertIn("eng+chi_sim", call.call_args.args[0])
            self.assertEqual(call.call_args.args[1], b"PNG")
        self.assertEqual(ocr._lines(runs, (100, 80), (100, 80)),
                         [dict(x=10, y=27, width=50, height=12, text="OPEN 10")])

    def test_resize_only_ocr_copy_and_strip_metadata(self):
        image = Image.new("RGB", (5120, 200))
        image.info["icc_profile"] = b"private"
        data = [run("en", [word("word", 10, 30)])]
        with patch.object(ocr, "_windows", return_value=[]), \
                patch.object(ocr, "_tesseract", return_value=data) as engine:
            result, _ = ocr.recognize(image)
        with Image.open(io.BytesIO(engine.call_args.args[0])) as sent:
            self.assertEqual(sent.size, (2560, 100))
            self.assertNotIn("icc_profile", sent.info)
        self.assertEqual(image.info["icc_profile"], b"private")
        self.assertEqual(result[0], dict(x=20, y=60, width=20, height=20, text="word"))

    def test_missing_ocr_is_nonfatal_and_language_is_validated(self):
        image = Image.new("RGB", (300, 90))
        with patch.object(ocr, "_windows", side_effect=subprocess.TimeoutExpired("ocr", 25)), \
                patch.object(ocr, "_tesseract", side_effect=FileNotFoundError):
            lines, warnings = ocr.recognize(image)
            self.assertFalse(lines)
            self.assertTrue(warnings)
            with self.assertRaises(ValueError):
                ocr.recognize(image, "en; echo")


if __name__ == "__main__":
    unittest.main()
