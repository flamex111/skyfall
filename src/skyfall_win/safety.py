"""Safety gate: every command passes here before it can touch the OS.

Rules (fail closed):
- Sends, deletes, payments and credential entry need explicit confirmation.
- Typing into a password field is refused outright; Skyfall never reads or
  types passwords.
- Shell metacharacters in `open` are refused; only an app name / path.
- Coordinates must land inside the target window.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from .commands import Command

RISKY_WORDS = re.compile(
    r"\b(send|delete|remove|pay|payment|buy|purchase|checkout|transfer|"
    r"password|otp|pin|cvv|card number|confirm order|place order|"
    r"uninstall|format|erase|submit)\b", re.I)
SHELL_CHARS = re.compile(r"[;&|<>`$]|\n|\r")


@dataclass
class Verdict:
    allowed: bool
    needs_confirm: bool = False
    reason: str = ""


def check(cmd: Command, *, focused_is_password: bool = False,
          element_text: str = "") -> Verdict:
    if cmd.verb == "type" and focused_is_password:
        return Verdict(False, reason="Refusing to type into a password field.")
    if cmd.verb == "open" and SHELL_CHARS.search(cmd.text):
        return Verdict(False, reason="Refusing to open a shell command.")
    if cmd.verb in ("click", "doubleclick", "rightclick", "move", "drag"):
        for x, y in cmd.coords():
            if not (0 <= x <= 1000 and 0 <= y <= 1000):
                return Verdict(False, reason=f"Point {x},{y} is outside the target window.")
    haystack = " ".join([cmd.text, element_text, " ".join(cmd.args)])
    if cmd.verb in ("click", "doubleclick", "press", "key", "type") and RISKY_WORDS.search(haystack):
        return Verdict(True, needs_confirm=True,
                       reason=f"This looks like it may {RISKY_WORDS.search(haystack).group(0).lower()} something.")
    if cmd.verb == "press" and any(a in ("alt+f4", "ctrl+alt+delete") for a in cmd.args):
        return Verdict(True, needs_confirm=True, reason="This closes the app / opens the security screen.")
    return Verdict(True)
