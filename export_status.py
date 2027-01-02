"""Inline export feedback shared by the two desktop PSD editors."""
import tkinter as tk
import webbrowser


PROJECT = "https://github.com/huanghe0932-rgb/superstorm-psd"
INVITE = "☆  去 GitHub 点 Star（可选）↗"


class ExportStatus(tk.Frame):
    def __init__(self, parent, paper, ink, accent, font):
        super().__init__(parent, bg=paper)
        self.columnconfigure(0, weight=1)
        self.message = tk.StringVar(self)
        label = tk.Label(self, textvariable=self.message, fg=ink, bg=paper, font=(font, 10),
                         width=1, anchor="w", justify="left")
        label.grid(row=0, column=0, sticky="ew")
        label.bind("<Configure>", lambda e: label.configure(wraplength=max(1, e.width - 6)))
        self.link = tk.Button(self, text=INVITE, command=self.open_project, cursor="hand2",
                              font=(font, 9), fg=accent, bg=paper, activebackground=paper,
                              activeforeground=ink, relief="flat", bd=0, padx=4, pady=3)

    def get(self):
        return self.message.get()

    def set(self, message):
        self.link.grid_remove()
        self.message.set(message)

    def saved(self, message):
        self.message.set(message)
        self.link.configure(text=INVITE)
        self.link.grid(row=0, column=1, padx=(8, 0))

    def open_project(self):
        # Only the fixed project URL leaves the app, and only on explicit activation.
        try:
            if webbrowser.open_new_tab(PROJECT):
                self.link.grid_remove()
                return
        except (OSError, webbrowser.Error):
            pass
        self.link.configure(text="未能打开 · 重试 GitHub ↗")
