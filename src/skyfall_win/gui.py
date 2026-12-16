"""Skyfall control panel — dark, calm, one big Stop button.

Dry-run is the default. Drive/Background need the mode switch flipped by
hand, and risky steps still ask first. Esc twice stops everything.
"""
from __future__ import annotations

import queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from . import win32
from .agent import MODES, Agent
from .creds import set_key

BG, CARD, INK, MUTED, ACCENT, DANGER = "#0b1020", "#151c33", "#eef2ff", "#93a0c2", "#5b8cff", "#ff5470"
PROVIDERS = ["demo:demo", "openai:gpt-5-mini", "anthropic:claude-sonnet-4-5",
             "gemini:gemini-2.5-flash", "openrouter:anthropic/claude-haiku-4.5",
             "ollama:llama3.2-vision", "lmstudio:local-model"]
KEY_ENV = {"openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
           "gemini": "GEMINI_API_KEY", "openrouter": "OPENROUTER_API_KEY"}


class Overlay:
    """Companion marker: shows where Skyfall is about to act."""

    def __init__(self, root: tk.Tk):
        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", "magenta")
        self.canvas = tk.Canvas(self.win, width=72, height=72, bg="magenta",
                                highlightthickness=0)
        self.canvas.pack()
        self.canvas.create_oval(6, 6, 66, 66, outline=ACCENT, width=4)
        self.canvas.create_oval(30, 30, 42, 42, fill=ACCENT, outline="")
        self.win.withdraw()
        self._job = None

    def point(self, x: int, y: int):
        def show():
            self.win.geometry(f"72x72+{x - 36}+{y - 36}")
            self.win.deiconify()
            self.win.lift()
            if self._job:
                self.win.after_cancel(self._job)
            self._job = self.win.after(1400, self.win.withdraw)
        self.win.after(0, show)


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Skyfall — talk, it clicks")
        try:
            import sys
            from pathlib import Path
            base = Path(getattr(sys, "_MEIPASS", Path(__file__).parents[2]))
            icon = base / "assets" / "skyfall.ico"
            if icon.exists():
                self.root.iconbitmap(str(icon))
        except Exception:
            pass
        self.root.geometry("760x640")
        self.root.configure(bg=BG)
        self.root.minsize(640, 520)
        self.agent: Agent | None = None
        self.events: queue.Queue = queue.Queue()
        self.windows: list[win32.Window] = []
        self._style()
        self._build()
        self.overlay = Overlay(self.root)
        self.refresh_windows()
        self.root.after(80, self._pump)

    def _style(self):
        s = ttk.Style()
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=INK, fieldbackground=CARD,
                    font=("Segoe UI", 10))
        s.configure("TButton", background=CARD, foreground=INK, padding=8,
                    borderwidth=0)
        s.map("TButton", background=[("active", "#1e2a4a")])
        s.configure("Accent.TButton", background=ACCENT, foreground="white",
                    font=("Segoe UI", 11, "bold"))
        s.configure("Danger.TButton", background=DANGER, foreground="white",
                    font=("Segoe UI", 11, "bold"))
        s.configure("TRadiobutton", background=BG, foreground=INK)
        s.configure("TCombobox", fieldbackground=CARD, background=CARD,
                    foreground=INK, arrowcolor=INK)
        s.configure("TEntry", fieldbackground=CARD, foreground=INK,
                    insertcolor=INK)

    def _build(self):
        pad = {"padx": 16, "pady": 6}
        tk.Label(self.root, text="✦ Skyfall", bg=BG, fg=INK,
                 font=("Segoe UI", 22, "bold")).pack(anchor="w", **pad)
        tk.Label(self.root, text="Bolo, click ho jayega. Dry-run default hai — "
                                 "pehle plan dekho, phir Drive.", bg=BG, fg=MUTED,
                 font=("Segoe UI", 10)).pack(anchor="w", padx=16)

        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", **pad)
        tk.Label(row, text="Target window", bg=BG, fg=MUTED).pack(side="left")
        self.win_var = tk.StringVar()
        self.win_box = ttk.Combobox(row, textvariable=self.win_var, state="readonly")
        self.win_box.pack(side="left", fill="x", expand=True, padx=8)
        ttk.Button(row, text="↻ Refresh", command=self.refresh_windows).pack(side="left")

        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", **pad)
        tk.Label(row, text="Model", bg=BG, fg=MUTED).pack(side="left")
        self.provider_var = tk.StringVar(value=PROVIDERS[0])
        ttk.Combobox(row, textvariable=self.provider_var,
                     values=PROVIDERS).pack(side="left", fill="x", expand=True, padx=8)
        self.key_entry = ttk.Entry(row, show="•", width=22)
        self.key_entry.pack(side="left", padx=4)
        ttk.Button(row, text="Save key", command=self.save_key).pack(side="left")

        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", **pad)
        self.mode_var = tk.StringVar(value="dry-run")
        for mode in MODES:
            ttk.Radiobutton(row, text=mode.title(), value=mode,
                            variable=self.mode_var).pack(side="left", padx=6)
        self.speak_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(row, text="Speak replies",
                        variable=self.speak_var).pack(side="right")

        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", **pad)
        self.task_entry = ttk.Entry(row, font=("Segoe UI", 12))
        self.task_entry.pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=6)
        self.task_entry.bind("<Return>", lambda e: self.run_task())
        ttk.Button(row, text="🎙 Bolo", command=self.voice).pack(side="left", padx=4)
        ttk.Button(row, text="▶ Run", style="Accent.TButton",
                   command=self.run_task).pack(side="left", padx=4)
        ttk.Button(row, text="■ Stop", style="Danger.TButton",
                   command=self.stop_task).pack(side="left")

        tk.Label(self.root, text="Esc Esc = sab ruk jayega. Send/delete/pay se pehle "
                                 "Skyfall hamesha puchega. Password kabhi nahi padhta.",
                 bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(anchor="w", padx=16)
        self.log_box = tk.Text(self.root, bg=CARD, fg=INK, relief="flat",
                               font=("Consolas", 10), wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True, padx=16, pady=10)

    # -------------------------------------------------------------- helpers
    def log(self, msg: str):
        self.events.put(("log", msg))

    def _pump(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "log":
                    self.log_box.configure(state="normal")
                    self.log_box.insert("end", payload + "\n")
                    self.log_box.see("end")
                    self.log_box.configure(state="disabled")
                elif kind == "confirm":
                    msg, done, answer = payload
                    answer.append(messagebox.askyesno("Skyfall — confirm karo", msg))
                    done.set()
        except queue.Empty:
            pass
        self.root.after(80, self._pump)

    def confirm(self, msg: str) -> bool:
        done, answer = threading.Event(), []
        self.events.put(("confirm", (msg, done, answer)))
        done.wait(timeout=120)
        return bool(answer and answer[0])

    def refresh_windows(self):
        if win32.IS_WINDOWS:
            self.windows = [w for w in win32.list_windows()
                            if "Skyfall" not in w.title]
            self.win_box["values"] = [w.title for w in self.windows]
            if self.windows:
                self.win_var.set(self.windows[0].title)
        else:
            self.win_box["values"] = ["(Windows pe chalao)"]
            self.win_var.set("(Windows pe chalao)")

    def selected_window(self):
        for w in self.windows:
            if w.title == self.win_var.get():
                return w
        return self.windows[0] if self.windows else None

    def save_key(self):
        vendor = self.provider_var.get().split(":")[0]
        env = KEY_ENV.get(vendor)
        value = self.key_entry.get().strip()
        if not env or not value:
            self.log("Is provider ke liye key nahi chahiye / key khaali hai.")
            return
        ok = set_key(env, value)
        self.key_entry.delete(0, "end")
        self.log("Key Windows Credential Manager mein save ho gayi. 🔐" if ok
                 else "Key is session ke liye set hai.")

    def voice(self):
        def work():
            try:
                from .voice import listen
                self.log("🎙 Sun raha hoon… bolo")
                text = listen()
                self.events.put(("log", f"🎙 Suna: {text}"))
                self.root.after(0, lambda: (self.task_entry.delete(0, "end"),
                                            self.task_entry.insert(0, text),
                                            self.run_task()))
            except Exception as e:
                self.log(f"Voice error: {e}")
        threading.Thread(target=work, daemon=True).start()

    def run_task(self):
        win = self.selected_window()
        task = self.task_entry.get().strip()
        if not win or not task:
            self.log("Pehle target window aur task chuno.")
            return
        if self.mode_var.get() in ("drive", "background") and not messagebox.askyesno(
                "Skyfall live", f"{self.mode_var.get().title()} mode mein Skyfall sach mein "
                                f"click/type karega:\n\n{task}\n\nChalau?"):
            return
        self.agent = Agent(provider=self.provider_var.get(), mode=self.mode_var.get(),
                           confirm=self.confirm, log=self.log,
                           marker=self.overlay.point, speak=self.speak_var.get())

        def work():
            try:
                result = self.agent.run(task, win)
                self.log(f"— Khatam: {result}")
            except Exception as e:
                self.log(f"Error: {e}")
        threading.Thread(target=work, daemon=True).start()

    def stop_task(self):
        if self.agent:
            self.agent.stop()
            self.log("■ Stop dabaa — ruk raha hai.")

    def mainloop(self):
        self.root.mainloop()


def main():
    App().mainloop()
