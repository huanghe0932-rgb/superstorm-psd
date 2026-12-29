"""All tests run locally without requiring model files."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from split_regions import separate


class RegionTests(unittest.TestCase):
    def split(self, image, **options):
        original = image.convert("RGBA")
        background, objects, method, warnings = separate(image, **options)
        composite = background.copy()
        for x, y, tile in objects:
            self.assertEqual(tile.mode, "RGBA")
            self.assertTrue(0 <= x <= image.width - tile.width)
            self.assertTrue(0 <= y <= image.height - tile.height)
            composite.alpha_composite(tile, (x, y))
        self.assertEqual(image.convert("RGBA").tobytes(), original.tobytes())
        error = np.abs(np.array(composite, dtype=np.int16) - np.asarray(original))
        self.assertLessEqual(error.max(), 1)
        return background, objects, method, warnings

    def test_flat_poster_has_two_movable_objects_and_repaired_background(self):
        image = Image.new("RGB", (201, 137), "ivory")
        draw = ImageDraw.Draw(image)
        draw.ellipse((13, 16, 85, 112), fill="teal")
        draw.rectangle((102, 79, 168, 110), fill="red")
        with patch("split_regions._find_model", side_effect=AssertionError):
            back, objects, method, _ = self.split(image, mode="flat")
        self.assertEqual(method, "flat")
        self.assertEqual(len(objects), 2)
        self.assertEqual(sorted((x, y) for x, y, _ in objects), [(13, 16), (102, 79)])
        self.assertEqual(back.getpixel((40, 50)), back.getpixel((0, 0)))
        self.assertEqual(back.getpixel((120, 82)), back.getpixel((0, 0)))

    def test_alpha_is_retained_exactly_and_objects_leave_no_ghosts(self):
        image = Image.new("RGBA", (115, 90))
        draw = ImageDraw.Draw(image)
        draw.ellipse((7, 8, 38, 72), fill=(27, 15, 133, 76))
        draw.rectangle((57, 2, 109, 61), fill=(165, 57, 23, 236))
        back, objects, method, _ = self.split(image, mode="flat")
        self.assertEqual((method, len(objects)), ("alpha", 2))
        self.assertEqual(back.getchannel("A").getextrema(), (0, 0))
        self.assertEqual(sorted(tile.getchannel("A").getextrema()[1]
                                for _, _, tile in objects), [76, 236])

    def test_gradient_and_soft_edge(self):
        gradient = np.linspace(75, 235, 300).astype("uint8")
        image = Image.fromarray(np.tile(gradient, (170, 1))).convert("RGB")
        draw = ImageDraw.Draw(image)
        draw.rectangle((42, 43, 182, 160), fill=(90, 55, 112))
        draw.rectangle((43, 44, 181, 159), fill=(5, 13, 253))
        back, objects, method, _ = self.split(image, mode="flat")
        self.assertEqual((method, len(objects)), ("flat", 1))
        self.assertAlmostEqual(back.getpixel((100, 100))[0], int(gradient[100]), delta=2)
        self.assertTrue(0 < objects[0][2].getpixel((0, 11))[3] < 255)

    def test_empty_and_tiny_speckles_are_not_objects(self):
        for color in ("red", (0, 0, 0, 0)):
            image = Image.new("RGBA", (65, 66), color)
            image.putpixel((20, 40), (5, 10, 20, 255))
            _, objects, method, warnings = self.split(image, mode="flat")
            self.assertEqual((method, objects), ("none", []))
            self.assertTrue(warnings)

    def test_object_budget_keeps_excess_shapes_visible(self):
        image = Image.new("RGBA", (280, 220), "white")
        pen = ImageDraw.Draw(image)
        for x in range(10, 250, 45):
            for y in range(12, 204, 37):
                pen.rectangle((x, y, x+15, y+22), fill="blue")
        _, objects, _, _ = self.split(image, mode="flat")
        self.assertEqual(len(objects), 12)

    def test_model_bytes_verified_before_loading(self):
        image = Image.new("RGB", (44, 46), "white")
        with tempfile.TemporaryDirectory() as temp:
            model = Path(temp) / "u2netp.onnx"
            with self.assertRaises(ValueError):
                separate(image, model=model)
            model.write_bytes(b"not a model")
            with patch("split_regions.cv2.dnn.readNetFromONNX", side_effect=AssertionError):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    separate(image, model=model)
                with patch("split_regions._find_model", return_value=model):
                    _, _, method, warnings = self.split(image)
                    self.assertEqual(method, "none")
                    self.assertTrue(any("检查" in msg for msg in warnings))

    def test_inpaint_only_under_selected_foreground(self):
        a = np.random.default_rng(1).integers(5, 100, size=(200, 200, 3), dtype=np.uint8)
        a[40:150, 40:110] = (237, 240, 250)
        mask = np.zeros((200, 200), dtype=np.uint8)
        mask[40:150, 40:110] = 255
        mask[40:42, 40:110] = 178
        with patch("split_regions._weights", return_value=b"sample"), \
                patch("split_regions._saliency", return_value=mask):
            back, objects, method, _ = self.split(Image.fromarray(a), model="test")
        self.assertEqual((method, len(objects)), ("u2netp", 1))
        self.assertLess(max(back.getpixel((81, 90))[:3]), 120)
        np.testing.assert_array_equal(np.asarray(back)[:, :, :3][mask == 0], a[mask == 0])

    def test_validation_and_fallback(self):
        image = Image.new("RGB", (56, 55), "black")
        ImageDraw.Draw(image).ellipse((5, 5, 28, 28), fill="white")
        with self.assertRaises(ValueError):
            separate(image, mode="invalid")
        with self.assertRaises(ValueError):
            separate(Image.new("RGB", (2, 4)))
        with patch("split_regions._find_model", return_value=None):
            _, objects, method, warnings = self.split(image)
            self.assertEqual((method, len(objects)), ("flat", 1))
            self.assertTrue(any("u2netp.onnx" in s for s in warnings))


if __name__ == "__main__":
    unittest.main()
