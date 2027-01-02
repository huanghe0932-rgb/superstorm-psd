"""Inline export feedback shared by the two desktop PSD editors."""
import tkinter as tk
import webbrowser


PROJECT = "https://github.com/huanghe0932-rgb/superstorm-psd"
INVITE = "★  去 GitHub 点 Star  ↗"


def short_name(path, limit=34):
    """Preserve both ends of long output names without crowding the editor."""
    name = path.name
    left = limit // 2
    return name if len(name) <= limit else name[:left] + "…" + name[left+1-limit:]


class ExportStatus(tk.Frame):
    def __init__(self, parent, paper, ink, accent, font):
        super().__init__(parent, bg=paper)
        self.columnconfigure(0, weight=1)
        self.skipped = False
        self.ink = ink
        self.message = tk.StringVar(self)
        self.label = tk.Label(self, textvariable=self.message, fg=ink, bg=paper, font=(font, 10),
                              width=1, anchor="w", justify="left")
        self.label.grid(row=0, column=0, sticky="ew")
        self.label.bind("<Configure>", lambda e: self.label.configure(wraplength=max(1, e.width - 6)))

        # Keep the file receipt on its own line, independent of the optional actions.
        cream = "#fff4d6"
        self.banner = tk.Frame(self, bg=cream, padx=10, pady=5,
                               highlightthickness=1, highlightbackground="#e6c57d")
        self.banner.columnconfigure(0, weight=1)
        self.invite = tk.Label(self.banner, text="帮你省了时间？欢迎点星支持更新",
                               font=(font, 10, "bold"), anchor="w", fg=ink, bg=cream)
        self.invite.grid(row=0, column=0, sticky="w")
        self.link = tk.Button(self.banner, text=INVITE, command=self.open_project, cursor="hand2",
                              font=(font, 11, "bold"), fg=ink, bg="#ffc247", activebackground="#ffb629",
                              activeforeground=ink, relief="flat", bd=0, padx=12, pady=5)
        self.skip = tk.Button(self.banner, text="暂时跳过", command=self.dismiss, cursor="hand2",
                              font=(font, 10), fg=ink, bg=cream, activebackground=cream,
                              activeforeground=accent, relief="flat", bd=0, padx=5, pady=5)
        self.skip.grid(row=0, column=2, padx=(10, 0))
        self.banner.bind("<Configure>", self.fit)

    def banner_height(self):
        # Vertical margins, border and gap above the invitation.
        return max(self.link.winfo_reqheight(), self.skip.winfo_reqheight()) + 2 * (
            int(self.banner["pady"]) + int(self.banner["highlightthickness"])) + 4

    def fit(self, event):
        # At high DPI, keep both actions fully visible even in the narrowest window.
        needed = self.invite.winfo_reqwidth() + self.link.winfo_reqwidth() + self.skip.winfo_reqwidth() + 44
        if event.width < needed:
            self.invite.grid_remove()
        else:
            self.invite.grid()

    def get(self):
        return self.message.get()

    def set(self, message):
        self.banner.grid_remove()
        self.link.grid_remove()
        self.label.configure(fg=self.ink)
        self.message.set(message)

    def saved(self, message):
        self.label.configure(fg="#126043")
        self.message.set(message)
        if self.skipped:
            return
        self.link.configure(text=INVITE)
        self.link.grid(row=0, column=1, padx=(8, 0))
        self.banner.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4, 0))

    def dismiss(self):
        # Do not prompt again in this editor window. No persistent preferences or tracking.
        self.skipped = True
        self.link.grid_remove()
        self.banner.grid_remove()

    def open_project(self):
        # Only the fixed project URL leaves the app, and only on explicit activation.
        try:
            if webbrowser.open_new_tab(PROJECT):
                self.dismiss()
                return
        except (OSError, webbrowser.Error):
            pass
        self.link.configure(text="未能打开 · 重试 GitHub ↗")
