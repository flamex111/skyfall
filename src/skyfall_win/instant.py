"""Instant commands: common requests handled locally, no model, no key.

Same safety gate and mode apply as for planner commands.
"""
from __future__ import annotations

import re

from .commands import Command

_MAP = [
    (r"scroll down( (\d+))?", lambda m: Command("scroll", ["down", m.group(2) or "5"])),
    (r"scroll up( (\d+))?", lambda m: Command("scroll", ["up", m.group(2) or "5"])),
    (r"(next|switch) tab", lambda m: Command("press", ["ctrl+tab"])),
    (r"(previous|prev|last) tab", lambda m: Command("press", ["ctrl+shift+tab"])),
    (r"zoom in", lambda m: Command("press", ["ctrl++"])),
    (r"zoom out", lambda m: Command("press", ["ctrl+-"])),
    (r"press (.+)", lambda m: Command("press", [m.group(1).replace(" ", "+").lower()])),
    (r"click", lambda m: Command("click", ["500", "500"])),
    (r"type (.+)", lambda m: Command("type", text=m.group(1))),
    (r"open (.+)", lambda m: Command("open", text=m.group(1).strip())),
    (r"(press )?enter", lambda m: Command("key", ["enter"])),
    (r"escape|esc", lambda m: Command("key", ["esc"])),
    (r"copy", lambda m: Command("press", ["ctrl+c"])),
    (r"paste", lambda m: Command("press", ["ctrl+v"])),
    (r"select all", lambda m: Command("press", ["ctrl+a"])),
    (r"save", lambda m: Command("press", ["ctrl+s"])),
    (r"undo", lambda m: Command("press", ["ctrl+z"])),
    (r"close (tab|window)", lambda m: Command("press", ["ctrl+w"])),
    (r"new tab", lambda m: Command("press", ["ctrl+t"])),
    (r"refresh|reload", lambda m: Command("press", ["f5"])),
    (r"back", lambda m: Command("press", ["alt+left"])),
    (r"forward", lambda m: Command("press", ["alt+right"])),
]


def instant(text: str) -> Command | None:
    t = text.strip().lower().rstrip(".!")
    for pattern, make in _MAP:
        m = re.fullmatch(pattern, t)
        if m:
            return make(m)
    return None
