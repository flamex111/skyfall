"""Agent loop: capture -> plan -> safety gate -> execute -> fresh frame.

Modes: dry-run (plan only), guide (point, never act), background (posted
messages, cursor untouched), drive (real mouse/keyboard).
Esc twice within a second stops everything, in every mode.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from . import safety, win32
from .commands import Command, norm_to_px, parse_plan
from .instant import instant
from .providers import Planner

MODES = ("dry-run", "guide", "background", "drive")


@dataclass
class Agent:
    provider: str = "demo:demo"
    mode: str = "dry-run"
    max_steps: int = 25
    confirm: Callable[[str], bool] = lambda msg: False
    log: Callable[[str], None] = print
    marker: Callable[[int, int], None] | None = None   # overlay point (screen px)
    speak: bool = False
    stop_event: threading.Event = field(default_factory=threading.Event)
    _history: list[str] = field(default_factory=list)
    _last_png_hash: str = ""

    # ------------------------------------------------------------ kill switch
    def _esc_watcher(self):
        last = 0.0
        was_down = False
        while not self.stop_event.is_set():
            down = win32.esc_pressed()
            if down and not was_down:
                now = time.time()
                if now - last < 1.0:
                    self.log("Esc twice — stopped.")
                    self.stop_event.set()
                    return
                last = now
            was_down = down
            time.sleep(0.03)

    def stop(self):
        self.stop_event.set()

    # ------------------------------------------------------------ execution
    def execute(self, cmd: Command, win: win32.Window,
                els: list[win32.Element]) -> str:
        el = next((e for e in els if e.index == cmd.element()), None)
        verdict = safety.check(cmd, focused_is_password=win32.focused_is_password(),
                               element_text=el.text if el else "")
        if not verdict.allowed:
            self.log(f"⛔ {cmd.raw}: {verdict.reason}")
            return "blocked"
        if verdict.needs_confirm and self.mode in ("background", "drive"):
            if not self.confirm(f"{cmd.raw}\n{verdict.reason} Continue?"):
                self.log(f"✋ Skipped after confirmation prompt: {cmd.raw}")
                return "skipped"
        if cmd.verb == "say":
            self.log(f"💬 {cmd.text}")
            if self.speak:
                from .voice import speak
                threading.Thread(target=speak, args=(cmd.text,), daemon=True).start()
            return "said"
        if cmd.verb == "done":
            return "done"
        if cmd.verb == "wait":
            time.sleep(min(10_000, int(cmd.args[0]) if cmd.args else 500) / 1000)
            return "waited"

        point = None
        if el is not None:
            point = ((el.rect[0] + el.rect[2]) // 2, (el.rect[1] + el.rect[3]) // 2)
        elif cmd.coords():
            point = norm_to_px(*cmd.coords()[0], win.rect)

        if self.mode in ("dry-run", "guide"):
            if point and self.marker:
                self.marker(*point)
            self.log(f"{'👉' if self.mode == 'guide' else '📝'} would {cmd.raw}")
            return "planned"

        if cmd.verb in ("click", "doubleclick", "rightclick") and point:
            btn = "right" if cmd.verb == "rightclick" else "left"
            if self.mode == "background":
                win32.background_click(win, *point, btn, cmd.verb == "doubleclick")
            else:
                win32.click_at(*point, btn, cmd.verb == "doubleclick")
        elif cmd.verb == "move" and point:
            if self.mode == "drive":
                win32.move_to(*point)
            elif self.marker:
                self.marker(*point)
        elif cmd.verb == "drag" and len(cmd.coords()) == 2:
            (x1, y1), (x2, y2) = [norm_to_px(x, y, win.rect) for x, y in cmd.coords()]
            if self.mode == "drive":
                win32.drag(x1, y1, x2, y2)
            else:
                self.log("📝 drag needs Drive mode; skipped in Background.")
                return "skipped"
        elif cmd.verb == "scroll":
            direction = cmd.args[0] if cmd.args else "down"
            amount = int(cmd.args[1]) if len(cmd.args) > 1 and cmd.args[1].isdigit() else 5
            if point and self.mode == "drive":
                win32.move_to(*point)
            win32.scroll(direction, amount)
        elif cmd.verb == "type":
            if self.mode == "background":
                win32.background_type(win, cmd.text)
            else:
                win32.type_text(cmd.text)
        elif cmd.verb in ("press", "key"):
            win32.press(cmd.args[0] if cmd.args else "enter")
        elif cmd.verb == "open":
            win32.open_app(cmd.text)
        self.log(f"✅ {cmd.raw}")
        return "acted"

    # ------------------------------------------------------------ main loop
    def run(self, task: str, win: win32.Window) -> str:
        self.stop_event.clear()
        watcher = threading.Thread(target=self._esc_watcher, daemon=True)
        if win32.IS_WINDOWS:
            watcher.start()
        run_dir = Path.home() / ".skyfall" / "runs"
        run_dir.mkdir(parents=True, exist_ok=True)
        journal = run_dir / f"{time.strftime('%Y%m%d-%H%M%S')}.jsonl"

        def note(event: dict):
            with journal.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"t": time.time(), **event}) + "\n")

        note({"task": task, "mode": self.mode, "provider": self.provider,
              "window": win.title})
        quick = instant(task)
        if quick is not None:
            els = win32.elements(win) if win32.IS_WINDOWS else []
            result = self.execute(quick, win, els)
            note({"instant": quick.raw, "result": result})
            self.stop_event.set()
            return result

        planner = Planner(self.provider)
        for step in range(self.max_steps):
            if self.stop_event.is_set():
                return "stopped"
            if win32.refresh(win) is None:
                self.log("Target window gayab/minimised — fail closed, ruk gaya.")
                return "window-lost"
            png = win32.capture_png(win)
            if png is None:
                self.log("Capture nahi ho paya — koi frame bheja nahi gaya.")
                return "capture-failed"
            changed = win32.frame_hash(png) != self._last_png_hash
            self._last_png_hash = win32.frame_hash(png)
            els = win32.elements(win)
            elements_text = "\n".join(e.describe(win) for e in els[:120])
            t0 = time.time()
            plan_text = planner.plan(task, png if changed or step == 0 else png,
                                     elements_text, self._history)
            note({"step": step, "plan_ms": round((time.time() - t0) * 1000),
                  "plan": plan_text})
            commands = parse_plan(plan_text)
            if not commands:
                self.log("Model ne koi command nahi diya — ruk gaya.")
                return "no-plan"
            for cmd in commands:
                if self.stop_event.is_set():
                    return "stopped"
                result = self.execute(cmd, win, els)
                self._history.append(cmd.raw)
                note({"cmd": cmd.raw, "result": result})
                if result == "done":
                    self.stop_event.set()
                    return "done"
                time.sleep(0.35)
        self.log("Step limit ho gaya.")
        return "step-limit"
