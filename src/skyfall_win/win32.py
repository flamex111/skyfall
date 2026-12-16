"""Windows native layer — stdlib ctypes only, no pywin32/pyautogui.

Capture: GDI BitBlt of the target window's rectangle only (fail closed:
minimised/invalid window -> no frame at all).
Input:   SendInput for Drive mode; PostMessage for Background mode so the
         user's real cursor never moves.
Elements: child-window enumeration with class/text/rect; password fields
         (ES_PASSWORD) are listed but their text is never read.
"""
from __future__ import annotations

import ctypes
import hashlib
import os
import sys
import time
from dataclasses import dataclass

from .png import downscale_rgb, encode_png

IS_WINDOWS = sys.platform == "win32"
if IS_WINDOWS:
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    kernel32 = ctypes.windll.kernel32
    shell32 = ctypes.windll.shell32
    # Per-monitor DPI awareness so rects/clicks agree on scaled displays.
    try:
        user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


@dataclass
class Window:
    hwnd: int
    title: str
    rect: tuple[int, int, int, int]

    @property
    def width(self): return self.rect[2] - self.rect[0]
    @property
    def height(self): return self.rect[3] - self.rect[1]


@dataclass
class Element:
    index: int
    hwnd: int
    cls: str
    text: str
    rect: tuple[int, int, int, int]
    is_password: bool = False

    def center_norm(self, win: Window) -> tuple[int, int]:
        cx = (self.rect[0] + self.rect[2]) // 2
        cy = (self.rect[1] + self.rect[3]) // 2
        return (round((cx - win.rect[0]) * 1000 / max(1, win.width)),
                round((cy - win.rect[1]) * 1000 / max(1, win.height)))

    def describe(self, win: Window) -> str:
        x, y = self.center_norm(win)
        label = "[password field]" if self.is_password else (self.text[:60] or "")
        return f"#{self.index} {self.cls} {label!r} at {x},{y}"


def _require():
    if not IS_WINDOWS:
        raise RuntimeError("Skyfall's native layer needs Windows; "
                           "use --provider demo:demo for an offline dry run.")


def list_windows() -> list[Window]:
    _require()
    out: list[Window] = []
    cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            if n > 0:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                r = RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                if r.right - r.left > 80 and r.bottom - r.top > 60:
                    out.append(Window(int(hwnd), buf.value,
                                      (r.left, r.top, r.right, r.bottom)))
        return True

    user32.EnumWindows(cb_type(cb), 0)
    return out


def foreground_window() -> Window | None:
    _require()
    hwnd = user32.GetForegroundWindow()
    for w in list_windows():
        if w.hwnd == hwnd:
            return w
    return None


def find_window(title_part: str) -> Window | None:
    title_part = title_part.lower()
    for w in list_windows():
        if title_part in w.title.lower():
            return w
    return None


def refresh(win: Window) -> Window | None:
    if not IS_WINDOWS or not user32.IsWindow(win.hwnd) or user32.IsIconic(win.hwnd):
        return None
    r = RECT()
    user32.GetWindowRect(win.hwnd, ctypes.byref(r))
    win.rect = (r.left, r.top, r.right, r.bottom)
    return win if win.width > 10 and win.height > 10 else None


def capture_png(win: Window, max_w: int = 1280) -> bytes | None:
    """PNG of the target window only; None (fail closed) if it can't be seen."""
    _require()
    if refresh(win) is None:
        return None
    w, h = win.width, win.height
    screen_dc = user32.GetDC(0)
    mem_dc = gdi32.CreateCompatibleDC(screen_dc)
    bmp = gdi32.CreateCompatibleBitmap(screen_dc, w, h)
    old = gdi32.SelectObject(mem_dc, bmp)
    try:
        if not gdi32.BitBlt(mem_dc, 0, 0, w, h, screen_dc,
                            win.rect[0], win.rect[1], 0x00CC0020):  # SRCCOPY
            return None

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [("biSize", ctypes.c_ulong), ("biWidth", ctypes.c_long),
                        ("biHeight", ctypes.c_long), ("biPlanes", ctypes.c_ushort),
                        ("biBitCount", ctypes.c_ushort), ("biCompression", ctypes.c_ulong),
                        ("biSizeImage", ctypes.c_ulong), ("biXPelsPerMeter", ctypes.c_long),
                        ("biYPelsPerMeter", ctypes.c_long), ("biClrUsed", ctypes.c_ulong),
                        ("biClrImportant", ctypes.c_ulong)]

        hdr = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        if not gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(hdr), 0):
            return None
        bgra = buf.raw
        rgb = bytearray(w * h * 3)
        rgb[0::3] = bgra[2::4]
        rgb[1::3] = bgra[1::4]
        rgb[2::3] = bgra[0::4]
        nw, nh, small = downscale_rgb(w, h, bytes(rgb), max_w)
        return encode_png(nw, nh, small)
    finally:
        gdi32.SelectObject(mem_dc, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem_dc)
        user32.ReleaseDC(0, screen_dc)


def frame_hash(png: bytes) -> str:
    return hashlib.sha256(png).hexdigest()[:16]


ES_PASSWORD = 0x0020
GWL_STYLE = -16


def elements(win: Window, cap: int = 200) -> list[Element]:
    _require()
    out: list[Element] = []
    cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def cb(hwnd, _):
        if len(out) >= cap or not user32.IsWindowVisible(hwnd):
            return len(out) < cap
        r = RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        if r.right - r.left < 4 or r.bottom - r.top < 4:
            return True
        cls_buf = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls_buf, 128)
        style = user32.GetWindowLongW(hwnd, GWL_STYLE)
        is_pw = bool(style & ES_PASSWORD)
        text = ""
        if not is_pw:  # password values are never read
            n = user32.GetWindowTextLengthW(hwnd)
            if 0 < n < 500:
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                text = buf.value
        out.append(Element(len(out) + 1, int(hwnd), cls_buf.value, text,
                           (r.left, r.top, r.right, r.bottom), is_pw))
        return True

    user32.EnumChildWindows(win.hwnd, cb_type(cb), 0)
    return out


def focused_is_password() -> bool:
    if not IS_WINDOWS:
        return False
    hwnd = user32.GetForegroundWindow()
    # GetGUIThreadInfo would give the focus hwnd; child scan is enough here.
    for w in list_windows():
        if w.hwnd == hwnd:
            return any(e.is_password for e in elements(w))
    return False


# ---------------------------------------------------------------- input ----
class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", ctypes.c_long), ("dy", ctypes.c_long),
                ("mouseData", ctypes.c_ulong), ("dwFlags", ctypes.c_ulong),
                ("time", ctypes.c_ulong), ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", ctypes.c_ushort), ("wScan", ctypes.c_ushort),
                ("dwFlags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT)]
    _fields_ = [("type", ctypes.c_ulong), ("u", _U)]


def _send(*inputs: _INPUT):
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))


def _mouse(flags, dx=0, dy=0, data=0):
    return _INPUT(0, _INPUT._U(mi=_MOUSEINPUT(dx, dy, data, flags, 0, None)))


def _key(vk, up=False, scan=0):
    flags = 0x0002 if up else 0
    if scan:
        flags |= 0x0004  # KEYEVENTF_UNICODE
    return _INPUT(1, _INPUT._U(ki=_KEYBDINPUT(vk, scan, flags, 0, None)))


def cursor_pos() -> tuple[int, int]:
    class POINT(ctypes.Structure):
        _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
    p = POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def move_to(x: int, y: int):
    _require()
    user32.SetCursorPos(x, y)


def click_at(x: int, y: int, button: str = "left", double: bool = False):
    _require()
    move_to(x, y)
    time.sleep(0.05)
    down, up = (0x0008, 0x0010) if button == "right" else (0x0002, 0x0004)
    for _ in range(2 if double else 1):
        _send(_mouse(down))
        time.sleep(0.04)
        _send(_mouse(up))
        time.sleep(0.06)


def drag(x1, y1, x2, y2):
    _require()
    move_to(x1, y1)
    _send(_mouse(0x0002))
    steps = 24
    for i in range(1, steps + 1):
        move_to(round(x1 + (x2 - x1) * i / steps), round(y1 + (y2 - y1) * i / steps))
        time.sleep(0.012)
    _send(_mouse(0x0004))


def scroll(direction: str, amount: int = 5):
    _require()
    delta = 120 * amount * (1 if direction == "up" else -1)
    _send(_mouse(0x0800, data=delta & 0xFFFFFFFF))


VK = {"enter": 0x0D, "esc": 0x1B, "tab": 0x09, "space": 0x20, "backspace": 0x08,
      "delete": 0x2E, "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
      "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
      "ctrl": 0x11, "control": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B,
      "cmd": 0x5B, "meta": 0x5B, **{f"f{i}": 0x6F + i for i in range(1, 13)}}


def _vk(name: str) -> int:
    name = name.lower()
    if name in VK:
        return VK[name]
    if len(name) == 1:
        return user32.VkKeyScanW(ord(name)) & 0xFF
    raise ValueError(f"unknown key {name!r}")


def press(combo: str):
    _require()
    keys = [_vk(k) for k in combo.lower().split("+") if k]
    _send(*[_key(k) for k in keys])
    time.sleep(0.03)
    _send(*[_key(k, up=True) for k in reversed(keys)])


def type_text(text: str):
    _require()
    for ch in text:
        if ch == "\n":
            press("enter")
            continue
        _send(_key(0, scan=ord(ch)), _key(0, up=True, scan=ord(ch)))
        time.sleep(0.008)


# ------------------------------------------------------- background mode ----
WM_LBUTTONDOWN, WM_LBUTTONUP = 0x0201, 0x0202
WM_RBUTTONDOWN, WM_RBUTTONUP = 0x0204, 0x0205
WM_CHAR, WM_KEYDOWN, WM_KEYUP = 0x0102, 0x0100, 0x0101
MK_LBUTTON, MK_RBUTTON = 0x0001, 0x0002


def _lparam(x: int, y: int) -> int:
    return (y & 0xFFFF) << 16 | (x & 0xFFFF)


def background_click(win: Window, x: int, y: int, button: str = "left", double=False):
    """Post the click to the window; the user's cursor never moves."""
    _require()
    cx, cy = x - win.rect[0], y - win.rect[1]
    down, up, mk = ((WM_RBUTTONDOWN, WM_RBUTTONUP, MK_RBUTTON) if button == "right"
                    else (WM_LBUTTONDOWN, WM_LBUTTONUP, MK_LBUTTON))
    for _ in range(2 if double else 1):
        user32.PostMessageW(win.hwnd, down, mk, _lparam(cx, cy))
        time.sleep(0.04)
        user32.PostMessageW(win.hwnd, up, 0, _lparam(cx, cy))
        time.sleep(0.06)


def background_type(win: Window, text: str):
    _require()
    for ch in text:
        user32.PostMessageW(win.hwnd, WM_CHAR, ord(ch), 0)
        time.sleep(0.008)


def open_app(name: str):
    _require()
    rc = shell32.ShellExecuteW(None, "open", name, None, None, 1)
    if rc <= 32:
        raise RuntimeError(f"Windows could not open {name!r} (code {rc})")


def esc_pressed() -> bool:
    return IS_WINDOWS and bool(user32.GetAsyncKeyState(0x1B) & 0x8000)


def doctor() -> list[tuple[str, bool, str]]:
    checks = [("Windows", IS_WINDOWS, sys.platform),
              ("Python 3.11+", sys.version_info >= (3, 11), sys.version.split()[0])]
    if IS_WINDOWS:
        wins = list_windows()
        checks.append(("Visible windows", bool(wins), f"{len(wins)} found"))
        checks.append(("Screen capture", bool(wins and capture_png(wins[0])),
                       "target-window BitBlt"))
    for var in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        checks.append((var, bool(os.environ.get(var)), "set" if os.environ.get(var) else "not set"))
    return checks
