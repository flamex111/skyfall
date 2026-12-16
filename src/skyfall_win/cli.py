"""Skyfall CLI: gui (default), doctor, windows, screenshot, run, demo."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import win32
from .agent import Agent, MODES


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="skyfall", description="Skyfall — talk, it clicks (Windows).")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("gui")
    sub.add_parser("doctor")
    sub.add_parser("windows")
    shot = sub.add_parser("screenshot")
    shot.add_argument("out")
    shot.add_argument("--target", default="")
    run = sub.add_parser("run")
    run.add_argument("--text", required=True)
    run.add_argument("--provider", default="demo:demo")
    run.add_argument("--mode", choices=MODES, default="dry-run")
    run.add_argument("--target", default="")
    run.add_argument("--voice", action="store_true", help="bol ke batao (Windows speech)")
    args = p.parse_args(argv)

    if args.cmd in (None, "gui"):
        from .gui import main as gui_main
        gui_main()
        return 0
    if args.cmd == "doctor":
        for name, ok, detail in win32.doctor():
            print(f"{'✅' if ok else '❌'} {name}: {detail}")
        return 0
    if args.cmd == "windows":
        for w in win32.list_windows():
            print(f"{w.title}  [{w.width}x{w.height} @ {w.rect[0]},{w.rect[1]}]")
        return 0

    win = win32.find_window(args.target) if args.target else win32.foreground_window()
    if win is None:
        print("Target window nahi mili. `skyfall windows` se list dekho.", file=sys.stderr)
        return 2
    if args.cmd == "screenshot":
        png = win32.capture_png(win)
        if png is None:
            print("Capture fail — window minimised hai?", file=sys.stderr)
            return 1
        Path(args.out).write_bytes(png)
        print(f"Saved {args.out} ({len(png)} bytes) — sirf '{win.title}' window.")
        return 0
    if args.cmd == "run":
        task = args.text
        if args.voice:
            from .voice import listen
            print("🎙 Bolo…")
            task = listen()
            print(f"Suna: {task}")

        def confirm(msg: str) -> bool:
            return input(f"\n{msg} [y/N] ").strip().lower() == "y"

        agent = Agent(provider=args.provider, mode=args.mode, confirm=confirm)
        print(f"Skyfall {args.mode} · {args.provider} · target: {win.title}")
        print("Esc Esc = stop.")
        result = agent.run(task, win)
        print(f"Khatam: {result}")
        return 0 if result in ("done", "planned", "acted", "said") else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
