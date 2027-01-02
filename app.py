"""Local image splitter, template editor and inspector for Superstorm PSD."""
import json
from queue import Queue
import sys
import tempfile
from threading import Thread
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from PIL import Image, ImageTk
from superstorm_psd import __version__, build, inspect_psd, scan_fonts, write_font_csv
from split_window import SplitWindow
from export_status import ExportStatus, short_name

PAPER, INK, ACCENT = "#f5f5ef", "#17293c", "#045abb"
FONT = "Microsoft YaHei UI"
BASE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent
PRESETS = {"Tide": BASE/"demo"/"print.json", **{
    key.title(): BASE/"templates"/(key + ".json") for key in ("orbit", "bloom", "citrus")
}}


class Studio:
    def __init__(self, root):
        self.root = root
        root.title(f"Superstorm PSD  ·  {__version__}")
        root.configure(bg=PAPER)
        root.geometry("940x620")
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)
        head = tk.Frame(root, bg=INK, padx=22, pady=14)
        head.grid(row=0, column=0, columnspan=2, sticky="ew")
        tk.Label(head, text="Superstorm   /   PSD", font=(FONT, 16, "bold"),
                 fg="white", bg=INK).pack(side="left")
        self.button(head, "Inspect PSD   检查图层", self.inspect, INK).pack(side="right")
        self.button(head, "Fonts   字体清单", self.fonts, INK).pack(side="right", padx=6)
        self.button(head, "Split   图片拆层", self.split, ACCENT).pack(side="right")
        # Keep the last packed action visible with larger Windows system fonts.
        root.after_idle(lambda: root.minsize(max(760, head.winfo_reqwidth()), 510))
        panel = tk.Frame(root, padx=20, pady=18, bg=PAPER)
        panel.grid(row=1, column=0, sticky="nsew")
        self.button(panel, "Open template   选择模板", self.choose, INK).pack(fill="x")
        presets = tk.Frame(panel, bg=PAPER)
        presets.pack(fill="x", pady=(8,0))
        self.presets = {}
        for key, file in PRESETS.items():
            if file.is_file():
                btn = self.button(presets, key, lambda p=file: self.load(p), INK)
                btn.configure(padx=5, pady=5)
                btn.pack(side="left", expand=True, fill="x", padx=1)
                self.presets[file] = btn
        self.name = tk.StringVar()
        tk.Label(panel, textvariable=self.name, fg=ACCENT, font=(FONT,10),
                 bg=PAPER, wraplength=250).pack(pady=10, anchor="w")
        self.button(panel, "Export PSD + PNG   导出", self.export, ACCENT).pack(side="bottom", fill="x")
        area = tk.Canvas(panel, width=262, bg=PAPER, highlightthickness=0)
        scroll = tk.Scrollbar(panel, command=area.yview)
        area.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right",fill="y",pady=14)
        area.pack(side="left",fill="both", expand=True, pady=14)
        self.fields = tk.Frame(area, bg=PAPER)
        area.create_window(0,0,window=self.fields,anchor="nw")
        self.fields.bind("<Configure>",lambda event:area.configure(scrollregion=area.bbox("all")))
        self.preview = tk.Label(root, bg="#e1e5e6", font=(FONT,11), fg=INK, wraplength=380)
        self.preview.grid(row=1,column=1,sticky="nsew",padx=(0,20),pady=18)
        self.status = ExportStatus(root, PAPER, INK, ACCENT, FONT)
        self.status.grid(row=2, column=0, columnspan=2, padx=20, pady=(0, 14), sticky="ew")
        self.load(PRESETS["Tide"])

    @staticmethod
    def button(parent, label, action, color):
        return tk.Button(parent, text=label, command=action, font=(FONT,10,"bold"), bg=color,
                         fg="white",activebackground="#0870dd",activeforeground="white",
                         cursor="hand2",relief="flat",bd=0,padx=12,pady=9)

    def choose(self):
        path = filedialog.askopenfilename(filetypes=[("JSON template","*.json")])
        if path:
            self.load(Path(path))

    def load(self, path):
        try:
            doc=json.loads(path.read_text(encoding="utf-8-sig"))
            values=doc.get("variables",{})
            if not isinstance(values,dict) or not doc.get("layers"):
                raise ValueError("Choose a template with layers. 请选择包含图层的模板。")
        except (AttributeError, OSError, ValueError) as e:
            messagebox.showerror("Template",str(e))
            return
        self.path=path
        for preset, btn in self.presets.items():
            btn.configure(bg=ACCENT if path == preset else INK)
        self.name.set(path.name)
        self.inputs={}
        for w in self.fields.winfo_children():
            w.destroy()
        for key,value in values.items():
            tk.Label(self.fields,text=key,fg=INK,bg=PAPER,font=(FONT,11,"bold")).pack(anchor="w")
            var=tk.StringVar(value=str(value))
            tk.Entry(self.fields,textvariable=var,width=25,font=(FONT,11),fg=INK,relief="solid",
                     bd=1).pack(fill="x",ipady=6,pady=(4,12))
            self.inputs[key]=var
        self.preview.configure(image="",text="Set the template values, then export to a new file.\n\n修改左侧变量，导出后在此预览。")
        self.status.set("Images use paths relative to the template.   图片路径相对于模板目录。")
        if path in PRESETS.values():
            sample=path.parent/"tide.png" if path == PRESETS["Tide"] else path.with_suffix(".png")
            if sample.exists():
                self.show(sample)
                self.status.set("Sample preview   示例预览  ·  Export to refresh   导出后更新")

    def show(self, path):
        with Image.open(path) as source:
            source.thumbnail((max(310,self.root.winfo_width()-390),max(225,self.root.winfo_height()-160)))
            self.photo=ImageTk.PhotoImage(source.copy())
        self.preview.configure(image=self.photo,text="")

    def export(self):
        path=filedialog.asksaveasfilename(defaultextension=".psd",filetypes=[("PSD","*.psd")])
        if not path:
            return
        self.status.set("正在导出 PSD 和 PNG…")
        try:
            dest=Path(path)
            report=build(self.path,dest,{k:v.get() for k,v in self.inputs.items()})
            self.show(dest.with_suffix(".png"))
            self.status.saved(f"Saved   已保存   ·   {short_name(dest)}  +  PNG")
            if report.get("warnings"):
                messagebox.showwarning("Review   请复核", "\n".join(report["warnings"]))
        except Exception as e:
            self.status.set("导出未完成，请检查文件后重试。")
            messagebox.showerror("Export",str(e))

    def split(self):
        SplitWindow(self.root, BASE, self.button)

    def fonts(self):
        FontWindow(self.root)

    def inspect(self):
        path=filedialog.askopenfilename(filetypes=[("PSD","*.psd")])
        if not path:
            return
        try:
            data=inspect_psd(Path(path))
            dialog=tk.Toplevel(self.root)
            dialog.title(Path(path).name)
            box=tk.Text(dialog,font=(FONT,11),width=62,height=20,padx=18,pady=18)
            box.pack(fill="both",expand=True)
            box.insert("end",f"{data['width']} × {data['height']} px   /   {len(data['layers'])} layers\n\n")
            for layer in reversed(data["layers"]):
                box.insert("end",f"{layer['kind']}   ·   {layer['name']}   {layer.get('text') or ''}\n")
            box.configure(state="disabled")
        except Exception as e:
            messagebox.showerror("Inspect",str(e))


class FontWindow:
    def __init__(self, root):
        self.dialog = tk.Toplevel(root, bg=PAPER, padx=18, pady=16)
        self.dialog.title("Fonts   字体清单")
        self.dialog.transient(root)
        self.dialog.grab_set()
        bar = tk.Frame(self.dialog, bg=PAPER)
        bar.pack(fill="x")
        self.files = Studio.button(bar, "选择 PSD（多选）", self.choose_files, INK)
        self.folder = Studio.button(bar, "选择文件夹", self.choose_folder, INK)
        self.copy = Studio.button(bar, "复制字体名称", self.copy_names, ACCENT)
        self.save = Studio.button(bar, "导出 CSV", self.export_csv, ACCENT)
        for button in (self.files, self.folder, self.copy, self.save):
            button.pack(side="left", padx=(0, 5))
        self.summary = tk.StringVar(value="本机只读扫描，包含子文件夹。仅识别可编辑文字，不检查本机缺字。")
        tk.Label(self.dialog, textvariable=self.summary, font=(FONT, 10), fg=INK,
                 bg=PAPER, anchor="w").pack(fill="x", pady=10)
        self.box = scrolledtext.ScrolledText(self.dialog, width=74, height=20, wrap="word",
                                            font=(FONT, 10), padx=12, pady=10, relief="flat")
        self.box.pack(fill="both", expand=True)
        self.display(None)

    def choose_files(self):
        paths = filedialog.askopenfilenames(parent=self.dialog, filetypes=[("PSD", "*.psd")])
        if paths:
            self.start(paths)

    def choose_folder(self):
        path = filedialog.askdirectory(parent=self.dialog, mustexist=True)
        if path:
            self.start([path])

    def start(self, paths):
        self.display(None)
        self.files.configure(state="disabled")
        self.folder.configure(state="disabled")
        self.summary.set("正在扫描文字图层…   Reading text layers…")
        result = Queue()

        def work():
            try:
                result.put(scan_fonts(paths))
            except ValueError as exc:
                result.put(str(exc))
            except Exception as exc:
                result.put(f"无法完成扫描 ({type(exc).__name__})")

        def poll():
            if result.empty():
                self.dialog.after(80, poll)
                return
            self.files.configure(state="normal")
            self.folder.configure(state="normal")
            report = result.get()
            if isinstance(report, str):
                self.summary.set(report)
            else:
                self.display(report)

        Thread(target=work, daemon=True).start()
        self.dialog.after(80, poll)

    def display(self, report):
        self.report = report
        self.copy.configure(state="normal" if report and report["fonts"] else "disabled")
        self.save.configure(state="normal" if report else "disabled")
        self.box.configure(state="normal")
        self.box.delete("1.0", "end")
        if report:
            self.summary.set(f"{report['files']} 个文件   ·   {len(report['fonts'])} 种字体   ·   "
                             f"{len(report['rows'])} 个文字段   ·   {len(report['warnings'])} 条提示")
            self.box.insert("end", "\n".join(report["fonts"]) or "未识别到字体")
            if report["warnings"]:
                self.box.insert("end", "\n\n请复核\n" + "\n".join(report["warnings"]))
            if report["rows"]:
                self.box.insert("end", "\n\n文件名   /   图层   /   字体   /   示例文案\n")
                for row in report["rows"]:
                    self.box.insert("end", "   ·   ".join(
                        row[key] for key in ("file", "layer", "font", "text")) + "\n")
            self.box.yview_moveto(0)
        self.box.configure(state="disabled")

    def copy_names(self):
        self.dialog.clipboard_clear()
        self.dialog.clipboard_append("\n".join(self.report["fonts"]))
        self.summary.set(f"已复制 {len(self.report['fonts'])} 种字体的 PostScript 名称")

    def export_csv(self):
        path = filedialog.asksaveasfilename(parent=self.dialog, initialfile="字体清单.csv",
                                           defaultextension=".csv", filetypes=[("CSV", "*.csv")],
                                           confirmoverwrite=False)
        if path:
            try:
                write_font_csv(self.report, path)
                self.summary.set(f"已保存   ·   {Path(path).name}")
            except (ValueError, OSError) as exc:
                messagebox.showerror("CSV", str(exc), parent=self.dialog)


def self_test(root, check_model=False):
    from image_split import split_image

    root.withdraw()
    messagebox.showerror = lambda *a, **kw: sys.exit(1)
    studio = Studio(root)
    with tempfile.TemporaryDirectory() as tmp:
        for name, path in PRESETS.items():
            studio.load(path)
            if not studio.preview.cget("image"):
                return 1
            result = build(path, Path(tmp)/(name+".psd"), {"title":"TEST"})
            if not any(layer["kind"] == "type" for layer in result["layers"]):
                return 1
        report = scan_fonts([tmp])
        if report["warnings"] or not report["fonts"] or report["files"] != len(PRESETS):
            return 1
        if {r["file"] for r in report["rows"] if r["text"] == "TEST"} != {
                name + ".psd" for name in PRESETS}:
            return 1
        write_font_csv(report, Path(tmp)/"fonts.csv")
        source, output = Path(tmp)/"flat.png", Path(tmp)/"layers.psd"
        image = Image.new("RGB", (600, 420), "white")
        image.paste("#225599", (60, 90, 240, 295))
        image.paste("#aa4422", (340, 110, 500, 320))
        image.save(source)
        split = split_image(source, output, ocr=False, mode="flat")
        if len(split["layers"]) < 3 or not output.with_suffix(".png").is_file():
            return 1
        if check_model:
            # Explicit integration check, with a local model and Chinese OCR installed.
            example = next(BASE/p/"split-input.png" for p in ("demo", "docs")
                           if (BASE/p/"split-input.png").is_file())
            ai = split_image(example, Path(tmp)/"example.psd")
            if ai["method"] != "u2netp" or ai["objects"] != 1:
                return 1
            if [r["text"] for r in ai["layers"] if r["kind"] == "type"] != ["LUMA", "柔光台灯"]:
                return 1
    return 0


if __name__=="__main__":
    window=tk.Tk()
    if sys.argv[1:] in (["--self-test"], ["--self-test-ai"]):
        try:
            sys.exit(self_test(window, sys.argv[1] == "--self-test-ai"))
        finally:
            window.destroy()
    studio = Studio(window)
    window.after(140, lambda: studio.show(BASE/"demo"/"tide.png")
                 if getattr(studio, "path", None) == PRESETS["Tide"] and
                 (BASE/"demo"/"tide.png").is_file() else None)
    window.mainloop()
