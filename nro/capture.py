"""Finding the game window and copying small parts of the screen (Win32 BitBlt)."""
import ctypes
from ctypes import wintypes

import numpy as np
import win32con
import win32gui
import win32process
import win32ui

from .gamefiles import EXE_NAME

_k32 = ctypes.windll.kernel32
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


def process_path(hwnd):
    try:
        _, pid = win32process.GetWindowThreadProcessId(hwnd)
        h = _k32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            return None
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(1024)
            if _k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                return buf.value
        finally:
            _k32.CloseHandle(h)
    except Exception:
        pass
    return None


def find_game_window(title_override=None):
    """(hwnd, exe path) of the visible game window, or (None, None).

    Matched by the process (nightreign.exe), so it works whatever the title says.
    title_override: match a window title instead (used by the test windows)."""
    found = []

    def cb(h, _):
        if found or not win32gui.IsWindowVisible(h):
            return
        if title_override:
            if title_override.lower() in win32gui.GetWindowText(h).lower():
                found.append((h, None))
            return
        p = process_path(h)
        if p and p.lower().endswith("\\" + EXE_NAME):
            l, t, r, b = win32gui.GetClientRect(h)
            if r - l > 200:  # the real game window, not a helper/splash window
                found.append((h, p))
    try:
        win32gui.EnumWindows(cb, None)
    except Exception:
        pass
    return found[0] if found else (None, None)


def client_rect(hwnd):
    l, t, r, b = win32gui.GetClientRect(hwnd)
    x, y = win32gui.ClientToScreen(hwnd, (l, t))
    return x, y, x + (r - l), y + (b - t)


def content_rect(rect, aspect=16 / 9):
    """The game's 16:9 picture inside its window (black bars on ultrawide/16:10 excluded)."""
    x, y, x2, y2 = rect
    w, h = x2 - x, y2 - y
    if w <= 0 or h <= 0:
        return rect
    if w / h > aspect:  # wider: bars left/right
        cw = round(h * aspect)
        cx = x + (w - cw) // 2
        return cx, y, cx + cw, y2
    ch = round(w / aspect)
    cy = y + (h - ch) // 2
    return x, cy, x2, cy + ch


ASPECTS = {"16:9": 16 / 9, "16:10": 16 / 10, "21:9": 64 / 27, "32:9": 32 / 9, "4:3": 4 / 3}


def aspect_key(rect):
    """Nearest common screen shape of the game window ("16:9", "21:9", ...)."""
    x, y, x2, y2 = rect
    if y2 <= y:
        return "16:9"
    r = (x2 - x) / (y2 - y)
    return min(ASPECTS, key=lambda k: abs(ASPECTS[k] - r))


def frac_box(content, frac):
    """[fx, fy, fw, fh] fractions -> screen box inside the content rect."""
    x, y, x2, y2 = content
    w, h = x2 - x, y2 - y
    fx, fy, fw, fh = frac
    return (x + round(fx * w), y + round(fy * h), x + round((fx + fw) * w), y + round((fy + fh) * h))


def grab(box):
    """Copy a screen rectangle (any monitor) -> uint8 BGR array. ~1-3 ms for a small box."""
    x, y, x2, y2 = box
    w, h = max(1, x2 - x), max(1, y2 - y)
    hdesk = win32gui.GetDesktopWindow()
    src = win32gui.GetWindowDC(hdesk)
    sdc = mdc = bmp = None
    try:
        sdc = win32ui.CreateDCFromHandle(src)
        mdc = sdc.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(sdc, w, h)
        mdc.SelectObject(bmp)
        mdc.BitBlt((0, 0), (w, h), sdc, (x, y), win32con.SRCCOPY)
        a = np.frombuffer(bmp.GetBitmapBits(True), np.uint8).reshape(h, w, 4)[:, :, :3].copy()
    finally:
        if bmp is not None:
            win32gui.DeleteObject(bmp.GetHandle())
        if mdc is not None:
            mdc.DeleteDC()
        if sdc is not None:
            sdc.DeleteDC()
        win32gui.ReleaseDC(hdesk, src)
    return a


def show_in_captures(hwnd, on):
    """Whether screenshots, screen sharing and our own grabs see this window (Windows 10 2004+)."""
    try:
        ctypes.windll.user32.SetWindowDisplayAffinity(int(hwnd), 0 if on else 0x11)
    except Exception:
        pass
