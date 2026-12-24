"""Click-through windows drawn over the game, and global hotkeys.

Windows positions are set natively in physical pixels (the game and screen
capture use physical pixels); Qt paints in logical pixels at the monitor's scale.
"""
import ctypes
import math
from ctypes import wintypes

import win32con
import win32gui
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import capture
from .card import CardRenderer

_user32 = ctypes.windll.user32
_SWP = win32con.SWP_NOACTIVATE | win32con.SWP_SHOWWINDOW


def monitor_scale(x, y):
    """Scale factor (1.0 = 96 dpi) of the monitor containing physical point (x, y)."""
    try:
        mon = _user32.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)
        dx, dy = ctypes.c_uint(), ctypes.c_uint()
        if ctypes.windll.shcore.GetDpiForMonitor(mon, 0, ctypes.byref(dx), ctypes.byref(dy)) == 0:
            return dx.value / 96.0
    except Exception:
        pass
    return 1.0


class _ClickThrough(QWidget):
    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool |
                         Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus |
                         Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self._native_done = False

    def _place(self, x, y, w_log, h_log, dpr):
        self.resize(max(1, w_log), max(1, h_log))
        if not self.isVisible():
            self.show()
        hwnd = int(self.winId())
        if not self._native_done:
            ex = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            ex |= (win32con.WS_EX_TRANSPARENT | win32con.WS_EX_LAYERED | win32con.WS_EX_TOOLWINDOW |
                   win32con.WS_EX_NOACTIVATE)
            win32gui.SetWindowLong(hwnd, win32con.GWL_EXSTYLE, ex)
            capture.show_in_captures(hwnd, False)  # never read our own card as game text (see show_card)
            self._native_done = True
        win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, int(x), int(y),
                              max(1, round(w_log * dpr)), max(1, round(h_log * dpr)), _SWP)


class CardWindow(_ClickThrough):
    def __init__(self):
        super().__init__()
        self.model = self.renderer = None
        self.in_captures = False

    def show_card(self, model, style, show, scale_phys, x, y, bounds, anchor="tl", reads=()):
        """Draw `model` at physical (x, y), kept inside `bounds`. anchor: which point of the
        card (x, y) is: "tl" top-left, "tc" top-centre, "tr" top-right, "br" bottom-right.
        reads: [(screen box, share of it that may be covered)] the scanner reads while this card
        shows. A card clear of them is left in screenshots and screen sharing; one that covers more
        is kept out, or the scanner would read the card instead of the game."""
        dpr = monitor_scale(x, y)
        sig = (model.key, model.lang, repr(sorted(style.items())) if isinstance(style, dict) else None,
               repr(show), scale_phys, x, y, bounds, anchor)
        if sig == getattr(self, "_sig", None) and self.isVisible():
            return  # same card in the same place: nothing to redraw
        self._sig = sig
        self.model = model
        self.renderer = CardRenderer(style, show, scale_phys / dpr)
        size = self.renderer.size(model)
        w, h = math.ceil(size.width()) + 1, math.ceil(size.height()) + 1
        if anchor == "tc":
            x -= w * dpr / 2
        elif anchor in ("tr", "br"):
            x -= w * dpr
        if anchor == "br":
            y -= h * dpr
        bx, by, bx2, by2 = bounds
        x = max(bx, min(x, bx2 - w * dpr))
        y = max(by, min(y, by2 - h * dpr))
        self._place(x, y, w, h, dpr)
        x2, y2 = x + w * dpr, y + h * dpr
        clear = all(max(0, min(x2, b[2]) - max(x, b[0])) * max(0, min(y2, b[3]) - max(y, b[1])) <=
                    share * (b[2] - b[0]) * (b[3] - b[1]) for b, share in reads)
        if clear != self.in_captures:
            self.in_captures = clear
            capture.show_in_captures(int(self.winId()), clear)
        self.repaint()  # draw the new card at once, not one frame after the resize

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if self.model and self.renderer:
            self.renderer.paint(p, self.model, QPointF(0.5, 0.5))
        p.end()


class BoxesWindow(_ClickThrough):
    """Outlines the read areas on the game (only while the Layout page asks for it)."""

    COLORS = {"weapon": "#e8c77a", "skill": "#b48cff", "card": "#5ec8ff"}

    def __init__(self):
        super().__init__()
        self.boxes = {}
        self.labels = {}

    def show_boxes(self, content, boxes, labels):
        x, y, x2, y2 = content
        dpr = monitor_scale(x, y)
        self.boxes, self.labels = boxes, labels
        self._place(x, y, round((x2 - x) / dpr), round((y2 - y) / dpr), dpr)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        f = QFont("Segoe UI")
        f.setPixelSize(max(10, round(H / 70)))
        f.setBold(True)
        p.setFont(f)
        for k, (fx, fy, fw, fh) in self.boxes.items():
            c = QColor(self.COLORS.get(k, "#ffffff"))
            r = QRectF(fx * W, fy * H, fw * W, fh * H)
            fill = QColor(c)
            fill.setAlpha(40)
            p.fillRect(r, fill)
            p.setPen(QPen(c, 2, Qt.DashLine))
            p.drawRect(r)
            p.setPen(c)
            p.drawText(r.topLeft() + QPointF(4, -5), self.labels.get(k, k))
        p.end()


# ------------------------------------------------------------------ hotkeys
MODS = {Qt.ControlModifier: 0x2, Qt.ShiftModifier: 0x4, Qt.AltModifier: 0x1, Qt.MetaModifier: 0x8}
_NAMED_VK = {Qt.Key_Insert: 0x2D, Qt.Key_Delete: 0x2E, Qt.Key_Home: 0x24, Qt.Key_End: 0x23,
             Qt.Key_PageUp: 0x21, Qt.Key_PageDown: 0x22, Qt.Key_Pause: 0x13, Qt.Key_ScrollLock: 0x91,
             Qt.Key_Space: 0x20, Qt.Key_Tab: 0x09}
WM_HOTKEY = 0x0312


def parse_hotkey(text):
    """'Ctrl+Shift+F8' -> (modifiers, virtual key) or None."""
    seq = QKeySequence(text or "")
    if seq.isEmpty():
        return None
    combo = seq[0]
    key, mods = combo.key(), combo.keyboardModifiers()
    if Qt.Key_F1 <= key <= Qt.Key_F24:
        vk = 0x70 + (key - Qt.Key_F1)
    elif Qt.Key_A <= key <= Qt.Key_Z or Qt.Key_0 <= key <= Qt.Key_9:
        vk = int(key)
    else:
        vk = _NAMED_VK.get(key)
    if vk is None:
        return None
    m = 0x4000  # MOD_NOREPEAT
    for q, w in MODS.items():
        if mods & q:
            m |= w
    return m, vk


class Hotkeys(QWidget):
    """Hidden native window that receives WM_HOTKEY."""
    triggered = Signal(str)

    def __init__(self):
        super().__init__()
        self.winId()  # create the native window without showing it
        self._ids = {}

    def set(self, name, text):
        """Register (or clear with empty text). Returns False if another app owns the combination."""
        hwnd = int(self.winId())
        if name in self._ids:
            _user32.UnregisterHotKey(hwnd, self._ids.pop(name))
        hk = parse_hotkey(text)
        if not hk:
            return not text
        hid = 0xB000 + len(self._ids) + hash(name) % 256
        if not _user32.RegisterHotKey(hwnd, hid, hk[0], hk[1]):
            return False
        self._ids[name] = hid
        return True

    def nativeEvent(self, event_type, message):
        try:
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY:
                for name, hid in self._ids.items():
                    if hid == msg.wParam:
                        self.triggered.emit(name)
                        return True, 0
        except Exception:
            pass
        return False, 0

    def clear(self):
        for name in list(self._ids):
            self.set(name, "")
