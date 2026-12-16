"""Command grammar shared by the planner, instant commands and executor.

One command per line, coordinates normalised to 0..1000 inside the target
window so a model never has to know the real pixel size:

    click 500 420          click #12          doubleclick #3
    rightclick 200 200     move 100 100       drag 100 100 800 100
    scroll down 5          type hello world   press ctrl+t
    key enter              wait 800           open notepad
    say Looking at it      done
"""
from __future__ import annotations

import re
import shlex
from dataclasses import dataclass, field


@dataclass
class Command:
    verb: str
    args: list[str] = field(default_factory=list)
    text: str = ""          # free-text payload for type/say/open
    raw: str = ""

    def coords(self) -> list[tuple[int, int]]:
        nums = [int(a) for a in self.args if re.fullmatch(r"-?\d+", a)]
        return [(nums[i], nums[i + 1]) for i in range(0, len(nums) - 1, 2)]

    def element(self) -> int | None:
        for a in self.args:
            m = re.fullmatch(r"#(\d+)", a)
            if m:
                return int(m.group(1))
        return None


VERBS = {
    "click", "doubleclick", "rightclick", "move", "drag", "scroll",
    "type", "press", "key", "wait", "open", "say", "done",
}
ALIASES = {"double-click": "doubleclick", "right-click": "rightclick",
           "tap": "click", "enter": "key", "finish": "done", "stop": "done"}


def parse_line(line: str) -> Command | None:
    line = line.strip().strip("`").strip()
    if not line or line.startswith("#") and not re.match(r"#\d", line):
        # planner comments; note "#12" alone is not a command either
        if not re.match(r"^(click|doubleclick|rightclick)\s+#\d+", line):
            return None
    # strip list numbering / bullets a model may add
    line = re.sub(r"^[-*•]\s+", "", line)
    line = re.sub(r"^\d+[.)]\s+", "", line)
    parts = line.split(None, 1)
    verb = ALIASES.get(parts[0].lower(), parts[0].lower())
    rest = parts[1].strip() if len(parts) > 1 else ""
    if verb not in VERBS:
        return None
    if verb in ("type", "say", "open"):
        return Command(verb, text=rest.strip('"').strip("'"), raw=line)
    try:
        args = shlex.split(rest)
    except ValueError:
        args = rest.split()
    if verb == "key" and not args:
        args = ["enter"]
    return Command(verb, args=[a.lower() if not a.startswith("#") else a for a in args], raw=line)


def parse_plan(text: str) -> list[Command]:
    out = []
    for line in text.splitlines():
        cmd = parse_line(line)
        if cmd:
            out.append(cmd)
            if cmd.verb == "done":
                break
    return out


def norm_to_px(nx: int, ny: int, rect: tuple[int, int, int, int]) -> tuple[int, int]:
    """Normalised 0..1000 point inside rect (left, top, right, bottom) -> screen px."""
    left, top, right, bottom = rect
    nx = max(0, min(1000, nx))
    ny = max(0, min(1000, ny))
    return (left + round((right - left) * nx / 1000),
            top + round((bottom - top) * ny / 1000))
