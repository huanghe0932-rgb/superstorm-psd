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
        studio.status.saved("next.psd")
        self.assertFalse(studio.status.banner.winfo_manager())
        self.browser.assert_called_once()

    def test_skip_keeps_receipt_and_next_export_works_without_prompt(self):
        studio = app.Studio(self.root)
        status = studio.status
        self.assertFalse(status.banner.winfo_manager())
        self.picker.return_value = str(self.dest)
        studio.export()
        self.assertEqual(status.banner.winfo_manager(), "grid")
        self.assertIn("Star", status.link.cget("text"))
        self.assertEqual(status.skip.cget("text"), "暂时跳过")
        saved = status.get()
        status.skip.invoke()
        self.assertFalse(status.banner.winfo_manager())
        self.assertEqual(status.get(), saved)
        self.assertTrue(self.dest.is_file())
        second = self.dest.with_name("海报" * 30 + "-第二版.PSD")
        self.picker.return_value = str(second)
        studio.export()
        self.assertTrue(second.is_file())
        self.assertTrue(second.with_suffix(".png").is_file())
        self.assertIn("…", status.get())
        self.assertIn("-第二版.PSD", status.get())
        self.assertFalse(status.banner.winfo_manager())
        self.error.assert_not_called()
        self.browser.assert_not_called()

    def test_narrow_banner_keeps_both_actions_and_restores_invitation(self):
        status = app.Studio(self.root).status
        status.saved("saved.psd")
        self.root.update_idletasks()
        event = tk.Event()
        event.width = status.link.winfo_reqwidth() + status.skip.winfo_reqwidth() + 48
        status.fit(event)
        self.assertFalse(status.invite.winfo_manager())
        self.assertEqual(status.link.winfo_manager(), "grid")
        self.assertEqual(status.skip.winfo_manager(), "grid")
        event.width += status.invite.winfo_reqwidth()
        status.fit(event)
        self.assertEqual(status.invite.winfo_manager(), "grid")
        status.set("working")
        self.assertFalse(status.banner.winfo_manager())
        self.browser.assert_not_called()

    def test_browser_failure_preserves_saved_message(self):
        studio = app.Studio(self.root)
        studio.status.saved("saved.psd")
        self.browser.side_effect = [False, OSError("no browser")]
        for _ in range(2):
            studio.status.link.invoke()
            self.assertEqual(studio.status.get(), "saved.psd")
            self.assertEqual(studio.status.link.winfo_manager(), "grid")
            self.assertEqual(studio.status.banner.winfo_manager(), "grid")
            self.assertIn("重试", studio.status.link.cget("text"))
        self.error.assert_not_called()
        studio.load(app.PRESETS["Tide"])
        self.assertFalse(studio.status.link.winfo_manager())
        self.picker.return_value = str(self.dest)
        with patch.object(app, "build", side_effect=OSError("disk error")):
            studio.export()
        self.error.assert_called_once()
        self.assertFalse(studio.status.link.winfo_manager())
        self.assertFalse(studio.status.banner.winfo_manager())
        self.assertIn("未完成", studio.status.get())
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
        self.assertEqual(window.status.banner.winfo_manager(), "grid")
        window.export()  # Existing output must not be overwritten.
        self.assertFalse(link.winfo_manager())
        self.assertFalse(window.status.banner.winfo_manager())
        wait()
        self.error.assert_called_once()
        self.assertFalse(link.winfo_manager())
        self.browser.assert_not_called()
