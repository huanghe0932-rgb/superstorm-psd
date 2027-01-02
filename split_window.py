"""Desktop workflow for splitting one flat image into a new PSD and PNG."""
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

import numpy as np
from PIL import Image, ImageTk
from export_status import ExportStatus, short_name

INK, PAPER, BLUE, MUTED = "#17293c", "#f5f5ef", "#045abb", "#526473"
FONT = "Microsoft YaHei UI"
METHODS = {"flat": "平面图形", "u2netp": "U²-NetP 主体", "alpha": "透明通道", "none": "未分离主体"}


def previews(plan):
    """Downsample the layers on the worker before drawing them in Tk."""
    scale = min(1, 1400 / max(plan.preview.size))

    def thumbnail(image):
        if scale == 1:
            return image
        size = tuple(max(1, round(n * scale)) for n in image.size)
        return image.resize(size, Image.Resampling.LANCZOS)

    original = thumbnail(plan.preview)
    subjects = Image.new("RGBA", original.size)
    for x, y, tile in plan.objects:
        subjects.alpha_composite(thumbnail(tile), (round(x * scale), round(y * scale)))
    return original, subjects, thumbnail(plan.background)


def analyze(source, options):
    from image_split import analyze_image

    ocr, flat, model = options
    plan = analyze_image(source, ocr=ocr, mode="flat" if flat else "auto", model=model)
    return plan, previews(plan)


def write(plan, output):
    from image_split import export_split

    return output, export_split(plan, output)


def install():
    from model_setup import install_model

    return install_model()


class SplitWindow:
    def __init__(self, root, base, button):
        self.source = self.plan = self.model = self.settings = None
        self.entries = []
        self.view = 0
        self.busy = False
        self.dialog = win = tk.Toplevel(root, bg=PAPER)
        win.title("图片拆层   /   Split Image")
        win.transient(root)
        win.protocol("WM_DELETE_WINDOW", self.close)
        win.grab_set()
        win.columnconfigure(0, weight=1)
        win.rowconfigure(1, weight=1)
        bar = tk.Frame(win, bg=INK, padx=18, pady=12)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew")
        self.open = button(bar, "打开图片   Open", self.choose, BLUE)
        self.open.pack(side="left")
        self.controls = [self.open]
        sample = next((base / d / "split-input.png" for d in ("demo", "docs")
                       if (base / d / "split-input.png").is_file()), None)
        if sample:
            demo = button(bar, "试用示例", lambda: self.load(sample), INK)
            demo.pack(side="left", padx=6)
            self.controls.append(demo)
        self.retry = button(bar, "重新分析", self.start, INK)
        self.retry.pack(side="left", padx=(6, 0))
        self.file = tk.Label(bar, bg=INK, fg="white", font=(FONT, 10), width=1, anchor="e",
                             text="本地处理   /   PNG · JPG · WebP")
        self.file.pack(side="right", fill="x", expand=True)

        stage = tk.Frame(win, bg=PAPER)
        stage.grid(row=1, column=0, sticky="nsew", padx=(18, 0), pady=16)
        tabs = tk.Frame(stage, bg=PAPER)
        tabs.pack(fill="x", pady=(0, 8))
        self.tabs = []
        for i, label in enumerate(("原图", "仅主体", "仅背景")):
            tab = button(tabs, label, lambda idx=i: self.switch(idx), INK)
            tab.configure(pady=5)
            tab.pack(side="left", fill="x", expand=True, padx=1)
            self.tabs.append(tab)
        self.preview = tk.Canvas(stage, width=1, height=1, bg="#e1e5e6", highlightthickness=0)
        self.preview.pack(fill="both", expand=True)
        self.preview.bind("<Configure>", self.render)

        side = tk.Frame(win, bg=PAPER, padx=18, pady=12)
        side.grid(row=1, column=1, sticky="nsew")
        panel_width = round(320 * max(1, win.winfo_fpixels("1i") / 96))

        def label(text, color=INK, size=10, bold=False):
            widget = tk.Label(side, bg=PAPER, fg=color, text=text, anchor="w", justify="left",
                              wraplength=panel_width, font=(FONT, size, "bold" if bold else "normal"))
            widget.pack(fill="x")
            return widget

        label("01    分离选项", INK, 12, True)
        self.ocr, self.flat = tk.BooleanVar(win, True), tk.BooleanVar(win, False)
        for value, title in [(self.ocr, "识别可编辑文字（OCR）"), (self.flat, "仅分离平面图形，跳过主体模型")]:
            toggle = tk.Checkbutton(side, bg=PAPER, activebackground=PAPER, fg=INK, text=title,
                                    variable=value, font=(FONT, 10), command=self.refresh)
            toggle.pack(anchor="w")
            self.controls.append(toggle)
        tools = tk.Frame(side, bg=PAPER)
        tools.pack(fill="x", pady=(3, 0))
        self.download = button(tools, "获取 AI 模型", self.get_model, BLUE)
        self.pick = button(tools, "选择本地…", self.choose_model, INK)
        self.reset = button(tools, "恢复自动", lambda: self.set_model(None), INK)
        for btn in (self.download, self.pick, self.reset):
            btn.configure(padx=9, pady=5)
            btn.pack(side="left", padx=(0, 5))
        label("可选下载   ·   rembg / U²-NetP   ·   约 4.6 MB", MUTED, 9)
        self.model_note = label("", MUTED, 9)
        ttk.Separator(side).pack(fill="x", pady=10)
        self.count = label("02    校对文字", INK, 12, True)
        label("每行可改字。清空该行可保留原来的像素文字。", MUTED, 9)
        self.fields = tk.Canvas(side, width=panel_width, height=66, bg=PAPER, highlightthickness=0)
        self.scroll = ttk.Scrollbar(self.fields, command=self.fields.yview)
        self.scroll.place(relx=1, anchor="ne", relheight=1)
        self.fields.configure(yscrollcommand=self.scroll.set)
        self.lines = tk.Frame(self.fields, bg=PAPER)
        self.lines.columnconfigure(1, weight=1)
        inner = self.fields.create_window(0, 0, anchor="nw", window=self.lines)
        self.fields.bind("<Configure>", lambda e: self.fields.itemconfigure(
            inner, width=max(1, e.width-self.scroll.winfo_reqwidth()-3)))
        self.lines.bind("<Configure>", lambda event: self.fields.configure(scrollregion=self.fields.bbox("all")))
        self.save = button(side, "导出分层 PSD + PNG", self.export, BLUE)
        self.save.pack(side="bottom", fill="x", pady=(8, 4))
        self.notes = scrolledtext.ScrolledText(side, height=3, width=30, wrap="word", relief="flat",
                                             bg=PAPER, fg=MUTED, font=(FONT, 9))
        self.notes.pack(side="bottom", fill="x")
        # Keep the export button and review notes visible when the editor is short.
        self.fields.pack(fill="both", expand=True, pady=(6, 0))
        win.bind("<MouseWheel>", lambda e: self.fields.yview_scroll(-1 if e.delta > 0 else 1, "units")
                 if e.widget != self.notes else None)
        self.show_notes([])
        self.status = ExportStatus(win, PAPER, INK, BLUE, FONT)
        self.status.grid(row=2, column=0, columnspan=2, sticky="ew", padx=18, pady=(4, 14))
        self.progress = ttk.Progressbar(self.status, mode="indeterminate", length=135)
        self.status.set("打开一张图片，自动分析后可校对识别结果。")
        self.refresh()
        win.update_idletasks()
        height = max(560, win.winfo_reqheight())
        minimum = height + self.status.banner_height()
        win.minsize(max(790, side.winfo_reqwidth()+320), minimum)
        win.geometry(f"{max(984, side.winfo_reqwidth()+570)}x{max(662, height+70, minimum)}")

    def choose(self):
        name = filedialog.askopenfilename(parent=self.dialog, filetypes=[
            ("图片", "*.png *.jpg *.jpeg *.webp")])
        if name:
            self.load(Path(name))

    def choose_model(self):
        name = filedialog.askopenfilename(parent=self.dialog, title="选择本地 u2netp.onnx",
                                           filetypes=[("U²-NetP", "*.onnx")])
        if name:
            self.set_model(Path(name))

    def get_model(self):
        if messagebox.askyesno(
            "获取 AI 主体分离模型",
            "从 rembg 的 GitHub 发布页下载 U²-NetP（约 4.6 MB）并保存到本机？\n\n"
            "仅下载模型，图片留在本机。遇到不匹配的同名文件将停止，不会覆盖。",
            parent=self.dialog,
        ):
            self.run("正在获取并校验模型…", install, (), self.model_ready)

    def model_ready(self, path):
        self.set_model(path)
        self.status.set("模型已就绪。请点「重新分析」应用到当前图片。" if self.source else "模型已就绪，请打开图片。")

    def set_model(self, model):
        self.model = model
        self.refresh()

    def options(self):
        return self.ocr.get(), self.flat.get(), None if self.flat.get() else self.model

    def refresh(self):
        enabled = not self.busy
        flat = self.flat.get()
        for widget in self.controls + self.entries:
            widget.configure(state="normal" if enabled else "disabled")
        for i, tab in enumerate(self.tabs):
            available = self.plan and (i != 1 or self.plan.objects)
            tab.configure(state="normal" if available else "disabled", bg=BLUE if self.view == i else INK)
        self.pick.configure(state="normal" if enabled and not flat else "disabled")
        self.download.configure(state="normal" if enabled and not flat else "disabled")
        self.reset.configure(state="normal" if enabled and self.model and not flat else "disabled")
        self.model_note.configure(text="不加载主体模型" if flat else
                                  f"本地模型 · {self.model.name[:32]}" if self.model else
                                  "自动查找本地模型，未找到时使用平面分离。")
        self.retry.configure(state="normal" if enabled and self.source else "disabled")
        stale = self.settings != self.options()
        self.save.configure(state="normal" if enabled and self.plan and not stale else "disabled")
        if enabled and self.plan:
            self.status.set("设置已变，请重新分析。" if stale else
                            f"{METHODS.get(self.plan.method, self.plan.method)}    ·    "
                            f"{len(self.plan.objects)} 个图像对象    ·    {len(self.plan.texts)} 行文字")

    def show_notes(self, warnings):
        self.notes.configure(state="normal")
        self.notes.delete("1.0", "end")
        self.notes.insert("end", "\n".join(dict.fromkeys(warnings)) or
                          "字体和遮挡区域为估算结果，请检查文字、边缘和背景。")
        self.notes.configure(state="disabled")

    def load(self, source):
        if self.confirm_reset():
            self.source = source
            self.file.configure(text=source.name[:44])
            self.start(confirmed=True)

    def confirm_reset(self):
        edited = self.plan and [entry.get() for entry in self.entries] != self.saved_texts
        return not edited or messagebox.askyesno("重新分析", "要放弃未导出的改字吗？", parent=self.dialog)

    def start(self, confirmed=False):
        if not confirmed and not self.confirm_reset():
            return
        for widget in self.lines.winfo_children():
            widget.destroy()
        self.entries.clear()
        self.fields.yview_moveto(0)
        self.count.configure(text="02    校对文字")
        self.show_notes([])
        self.plan = None
        self.view = 0
        self.photo = self._shown = self.thumbnails = None
        self.settings = self.options()
        self.render()
        self.run("正在本机分析，请稍候…", analyze, (self.source, self.settings), self.display)

    def run(self, status, action, args, done):
        self.busy = True
        self.refresh()
        self.status.set(status)
        self.progress.grid(row=0, column=1)
        self.progress.start()
        results = Queue()

        def work():
            try:
                results.put((action(*args), None))
            except Exception as exc:
                results.put((None, str(exc) or type(exc).__name__))

        def poll():
            try:
                value, error = results.get_nowait()
            except Empty:
                self.dialog.after(80, poll)
                return
            self.busy = False
            self.progress.stop()
            self.progress.grid_remove()
            self.refresh()
            if error:
                self.status.set("未完成，请检查文件及分离选项后重试。")
                messagebox.showerror("图片拆层", error, parent=self.dialog)
            else:
                done(value)

        Thread(target=work).start()
        self.dialog.after(80, poll)

    def display(self, result):
        self.plan, self.thumbnails = result
        plan = self.plan
        self.saved_texts = [row["text"] for row in plan.texts]
        self.count.configure(text=f"02    校对文字   ·   {len(plan.texts)} 行")
        for i, row in enumerate(plan.texts):
            tk.Label(self.lines, text=f"{i+1:02}", font=(FONT, 9), fg=MUTED, bg=PAPER).grid(row=i, column=0)
            entry = tk.Entry(self.lines, width=1, relief="flat", font=(FONT, 10), fg=INK)
            entry.insert(0, row["text"])
            entry.grid(row=i, column=1, padx=6, pady=3, ipady=5, sticky="ew")
            entry.bind("<FocusIn>", lambda e, n=i: self.focus(n))
            self.entries.append(entry)
        self.switch(0)
        self.show_notes(plan.warnings)
        self.refresh()

    def switch(self, view):
        self.view = view
        for i, tab in enumerate(self.tabs):
            tab.configure(bg=BLUE if view == i else INK)
        self.render()

    def focus(self, index):
        entry = self.entries[index]
        start = entry.winfo_y()
        end = start + entry.winfo_height()
        y0 = self.fields.canvasy(0)
        if start < y0 or end > y0 + self.fields.winfo_height():
            self.fields.yview_moveto(start / max(self.lines.winfo_height(), 1))
        self.switch(0)

    def render(self, event=None):
        canvas = self.preview
        w, h = canvas.winfo_width(), canvas.winfo_height()
        canvas.delete("all")
        if not self.plan:
            canvas.create_text(w//2, h//2, fill=MUTED, font=(FONT, 12),
                               text="选择图片后在这里对照原图")
            return
        image = self.thumbnails[self.view]
        source = self.plan.preview
        ratio = min(max(1, w-28)/source.width, max(1, h-28)/source.height, 1)
        size = (max(1, round(source.width*ratio)), max(1, round(source.height*ratio)))
        if self._shown != (self.view, size):
            thumb = image.resize(size, Image.Resampling.BILINEAR)
            if thumb.getchannel("A").getextrema()[0] < 255:
                cols = np.arange(size[0]) // 12
                rows = np.arange(size[1])[:, None] // 12
                gray = np.where((rows ^ cols) & 1, 162, 192).astype(np.uint8)
                thumb = Image.alpha_composite(Image.fromarray(gray).convert("RGBA"), thumb)
            self.photo = ImageTk.PhotoImage(thumb)
            self._shown = self.view, size
        left, top = (w-size[0])//2, (h-size[1])//2
        canvas.create_image(left, top, image=self.photo, anchor="nw")
        focus = self.dialog.focus_get()
        if self.view == 0 and focus in self.entries:
            row = self.plan.texts[self.entries.index(focus)]
            if all(key in row for key in ("x", "y", "width", "height")):
                x, y = left + ratio*row["x"], top + ratio*row["y"]
                canvas.create_rectangle(x-3, y-3, x+ratio*row["width"]+3, y+ratio*row["height"]+3,
                                        outline=BLUE, width=2)

    def export(self):
        name = filedialog.asksaveasfilename(parent=self.dialog, initialdir=self.source.parent,
                                            initialfile=self.source.stem+"-layers.psd", confirmoverwrite=False,
                                            defaultextension=".psd", filetypes=[("PSD", "*.psd")])
        if not name:
            return
        for row, entry in zip(self.plan.texts, self.entries):
            row["text"] = entry.get()
        self.run("正在写入并核验 PSD…", write, (self.plan, Path(name)), self.saved)

    def saved(self, result):
        output, report = result
        self.saved_texts = [entry.get() for entry in self.entries]
        self.show_notes([*self.plan.warnings, *report.get("warnings", [])])
        count = sum(layer["kind"] == "type" for layer in report["layers"])
        self.status.saved(f"已保存   ·   {len(report['layers'])} 层，含 {count} 行可编辑文字   ·   {short_name(output, 20)}  +  PNG")

    def close(self):
        if not self.busy and self.confirm_reset():
            self.dialog.destroy()
