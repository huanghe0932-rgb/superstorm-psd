"""Exercise both desktop export paths without opening a browser or file picker."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

try:
    import tkinter as tk
except ImportError:
    tk = None
else:
    import app


@unittest.skipIf(tk is None, "Tk is unavailable")
class ExportStatusTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(str(exc))
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.addCleanup(self.root.update_idletasks)
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.dest = Path(temp) / "本地输出.psd"
        self.browser = self.enterContext(patch("webbrowser.open_new_tab", return_value=True))
        self.picker = self.enterContext(patch.object(app.filedialog, "asksaveasfilename", return_value=""))
        self.error = self.enterContext(patch.object(app.messagebox, "showerror"))
        self.enterContext(patch.object(app.messagebox, "showwarning"))

    def test_template_link_is_optional_and_does_not_send_filenames(self):
        studio = app.Studio(self.root)
        link = studio.status.link
        studio.export()  # Cancel.
        self.assertFalse(link.winfo_manager())
        self.picker.return_value = str(self.dest)
        studio.export()
        self.error.assert_not_called()
        self.assertTrue(self.dest.is_file())
        self.assertTrue(self.dest.with_suffix(".png").is_file())
        self.assertIn(self.dest.name, studio.status.get())
        self.assertEqual(link.winfo_manager(), "grid")
        self.browser.assert_not_called()
        link.invoke()
        self.browser.assert_called_once_with("https://github.com/huanghe0932-rgb/superstorm-psd")
        self.assertFalse(link.winfo_manager())

    def test_browser_failure_preserves_saved_message(self):
        studio = app.Studio(self.root)
        studio.status.saved("saved.psd")
        self.browser.side_effect = [False, OSError("no browser")]
        for _ in range(2):
            studio.status.link.invoke()
            self.assertEqual(studio.status.get(), "saved.psd")
            self.assertEqual(studio.status.link.winfo_manager(), "grid")
        self.error.assert_not_called()
        studio.load(app.PRESETS["Tide"])
        self.assertFalse(studio.status.link.winfo_manager())
        self.picker.return_value = str(self.dest)
        with patch.object(app, "build", side_effect=OSError("disk error")):
            studio.export()
        self.error.assert_called_once()
        self.assertFalse(studio.status.link.winfo_manager())
        self.assertEqual(self.browser.call_count, 2)

    def test_split_shows_link_only_after_success(self):
        window = app.SplitWindow(self.root, app.BASE, app.Studio.button)
        window.dialog.withdraw()
        window.ocr.set(False)
        window.flat.set(True)
        source = self.dest.parent / "poster.png"
        image = Image.new("RGB", (400, 300), "white")
        image.paste("#225599", (90, 60, 260, 240))
        image.save(source)

        def wait():
            deadline = time.monotonic() + 15
            while window.busy:
                self.assertLess(time.monotonic(), deadline)
                self.root.update()
                time.sleep(.01)

        window.load(source)
        wait()
        self.error.assert_not_called()
        link = window.status.link
        window.export()  # Cancel.
        self.assertFalse(link.winfo_manager())
        self.picker.return_value = str(self.dest)
        window.export()
        self.assertFalse(link.winfo_manager())
        wait()
        self.error.assert_not_called()
        self.assertTrue(self.dest.is_file())
        self.assertIn(self.dest.name, window.status.get())
        self.assertEqual(link.winfo_manager(), "grid")
        window.export()  # Existing output must not be overwritten.
        self.assertFalse(link.winfo_manager())
        wait()
        self.error.assert_called_once()
        self.assertFalse(link.winfo_manager())
        self.browser.assert_not_called()
