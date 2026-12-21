"""Quick checks for "is a menu open?", so the text reader only runs when there is
something to read. Each check costs a few milliseconds and needs no text, so it works
in every game language and with any input device (keyboard, pad, rebound keys).

Both look only at long straight lines of the game's own frames, never at colours: the
menu panels are see-through, so their colours change with the world behind them, but
the edges of their frames stay where they are.

* Menu (equipment, map and the other tabs): the row of tab icons under the health bars
  is framed by long horizontal lines. The line pattern there is compared with the one
  measured on 63 menu screenshots (keyboard and pad, several languages).
* Item popup (shop, reward picker): the item's square icon frame, two long vertical
  lines 122 px apart (1080p). The popup sits at different x places, so any pair counts.

Measured on ~370 1080p screenshots (171 menus, 11 popups, 187 gameplay): menus score
0.44-1.0 (the full-screen map details lowest), gameplay at most 0.27 but for one 0.46;
popups 27-47, gameplay up to 27. With the thresholds below the reader runs on 4% of
gameplay screens and on every menu and popup (bar the rare "+1 weapon" screen).
A false "open" only costs one text read; a missed menu would cost a card, so the
thresholds lean towards "open".
"""
import json
import logging

import numpy as np

from . import paths

log = logging.getLogger(__name__)


class ScreenCheck:
    MENU = (60, 120, 640, 260)  # 1080p box of the tab row
    POPUP = (560, 250, 1000, 360)  # 1080p strip with the popup's icon frame
    MENU_MIN = 0.35
    POPUP_MIN = 22.0
    POPUP_W = 122

    def __init__(self):
        try:
            d = json.loads((paths.RES / "menu_lines.json").read_text(encoding="utf8"))
            self.menu_profile = np.array(d["profile"], np.float32)
        except Exception:
            log.exception("menu template missing: the menu check is off (always read)")
            self.menu_profile = None

    @staticmethod
    def box(content, b):
        """A 1080p box -> screen pixels inside the game picture."""
        x, y, x2, y2 = content
        kx, ky = (x2 - x) / 1920, (y2 - y) / 1080
        return (x + round(b[0] * kx), y + round(b[1] * ky), x + round(b[2] * kx), y + round(b[3] * ky))

    @staticmethod
    def _gray(img, size):
        import cv2
        g = cv2.cvtColor(np.ascontiguousarray(img[:, :, :3]), cv2.COLOR_BGR2GRAY)
        w, h = size
        if abs(g.shape[1] - w) > 0.03 * w or abs(g.shape[0] - h) > 0.03 * h:
            g = cv2.resize(g, size, interpolation=cv2.INTER_AREA)  # another resolution
        else:  # about 1080p: keep the lines sharp, just trim / pad to size
            g = np.pad(g[:h, :w], ((0, max(0, h - g.shape[0])), (0, max(0, w - g.shape[1]))), mode="edge")
        return g.astype(np.float32)

    @staticmethod
    def _edges(g, axis):
        """|change| over two pixels: a 1-px line counts fully wherever it falls between pixels."""
        return np.abs(g[2:] - g[:-2]) if axis == 0 else np.abs(g[:, 2:] - g[:, :-2])

    def menu_score(self, img):
        """img: grab of box(content, MENU). Correlation of its horizontal lines with a menu's."""
        if self.menu_profile is None:
            return 1.0
        b = self.MENU
        g = self._gray(img, (b[2] - b[0], b[3] - b[1]))
        p = np.median(self._edges(g, 0), axis=1)
        t = self.menu_profile
        if p.shape != t.shape:
            return 0.0
        p, t = p - p.mean(), t - t.mean()
        d = float(np.sqrt((p * p).sum() * (t * t).sum()))
        return float((p * t).sum() / d) if d else 0.0

    REWARD_X = 720  # icon frame left of this: the shop's popup (x 638); right: the reward picker's (797)

    # the status page (a tab of the menu) shows a weapon's popup over the stats, its icon frame
    # at x 492-614, y 322-460 for the first slot
    STATUS = (400, 330, 800, 450)
    STATUS_X = 491  # seen at 490-492; other menu lines make pairs at 497 and 599

    def popup_where(self, img, b=None):
        """(score, frame x in 1080p) of the item popup's icon frame in a grab of box(content, b)."""
        b = b or self.POPUP
        g = self._gray(img, (b[2] - b[0], b[3] - b[1]))
        p = np.median(self._edges(g, 1), axis=0)
        q = np.maximum(p[:-1], p[1:])
        w = self.POPUP_W
        if q.size <= w:
            return 0.0, 0
        pair = np.minimum(q[:-w], q[w:])
        return float(pair.max()), b[0] + 1 + int(pair.argmax())

    def popup_score(self, img):
        """img: grab of box(content, POPUP). Strength of the weakest of two long vertical lines
        POPUP_W apart (the item icon's frame), best place along the strip."""
        b = self.POPUP
        g = self._gray(img, (b[2] - b[0], b[3] - b[1]))
        p = np.median(self._edges(g, 1), axis=0)
        q = np.maximum(p[:-1], p[1:])  # 1 px either way
        w = self.POPUP_W
        if q.size <= w:
            return 0.0
        return float(np.minimum(q[:-w], q[w:]).max())
