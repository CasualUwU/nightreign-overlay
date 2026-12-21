"""Find which Nightlord the expedition is against, from the game's own Nightlord icons
(read from the player's install), in two places:
  1. the round badge at the lower left of the in-run map;
  2. the top-left corner of character selection, which shows the expedition's target.
"""
import logging
import time

import numpy as np

from . import paths

log = logging.getLogger(__name__)


class NightlordFinder:
    # The in-run map shows the expedition's Nightlord in a round badge at its lower left
    # (measured on 1920x1080 screenshots of all ten Nightlords: centre 1171,838, 92 px).
    BADGE = (1171 / 1920, 838 / 1080, 92 / 1080)
    # Character selection shows the target's icon in its top-left corner. It comes in two layouts
    # (1080p: centre 83,65 at 84 px in an English screenshot; 136,82 at 117 px in zh-TW play).
    # The UI keeps to the left edge and scales with the height, so x is in heights too.
    CORNERS = ((83 / 1080, 65 / 1080, 84 / 1080), (136 / 1080, 82 / 1080, 117 / 1080))
    CORNER_TOL = (0.08, 0.02)  # room for the icon to sit elsewhere in other languages (parts of the height)
    BADGE_SCALES = (0.92, 0.96, 1.0, 1.04, 1.08)
    BADGE_SCORE = 0.6  # right Nightlord 0.62-0.80, others and other screens below 0.59
    BADGE_LEAD = 0.2  # ahead of the next Nightlord by 0.22-0.41; never by more than 0.16 elsewhere
    # live: a dimmer badge (map over a bright scene) scores 0.52-0.60 but stays 0.4+ ahead of the rest;
    # other screens reached that twice in a day for one read, so such a hit needs two reads in a row
    BADGE_LOW, BADGE_FAR = 0.5, 0.4

    def __init__(self, gd=None, min_score=0.85):
        self.gd = gd
        self._icons = None
        self._templates = {}  # (picture height, icon size) -> [(boss, size, gray, mask)]
        self._near_logged = {}

    def _load_icons(self):
        """The game's Nightlord icons (normal and Everdark art) as grey + mask, full size."""
        import cv2
        cv2.setNumThreads(1)  # a background job: keep it to one core
        self._icons = []
        d = paths.text_dir() / "icons" / "boss"
        for f in sorted(d.glob("*.png")):
            img = cv2.imread(str(f), cv2.IMREAD_UNCHANGED)
            if img is None or img.ndim != 3 or img.shape[2] != 4:
                continue
            boss, n = (int(x) for x in f.stem.split("_"))
            if n % 2:  # 0/2 = icon (normal/Everdark); 1/3 = the same art, large
                continue
            a = img[:, :, 3].astype(np.float32) / 255
            gray = (cv2.cvtColor(img[:, :, :3], cv2.COLOR_BGR2GRAY) * a).astype(np.uint8)
            self._icons.append((boss, gray, (a > 0.5).astype(np.uint8) * 255))
        log.info("nightlord icons: %d", len(self._icons))

    def _templates_for(self, h, size):
        import cv2
        key = (h, size)
        if key not in self._templates:
            out = []
            for boss, gray, mask in self._icons:
                for k in self.BADGE_SCALES:
                    s = max(8, round(size * h * k))
                    out.append((boss, s, cv2.resize(gray, (s, s), interpolation=cv2.INTER_AREA),
                                cv2.resize(mask, (s, s), interpolation=cv2.INTER_NEAREST)))
            self._templates = {k: v for k, v in self._templates.items() if k[0] == h}  # one picture size
            self._templates[key] = out
        return self._templates[key]

    def badge_box(self, content):
        """Screen box around the map's Nightlord badge (with room for its size and place to vary)."""
        x, y, x2, y2 = content
        w, h = x2 - x, y2 - y
        cx, cy = x + self.BADGE[0] * w, y + self.BADGE[1] * h
        r = self.BADGE[2] * h * max(self.BADGE_SCALES) / 2 + max(4, round(0.012 * h))
        return (round(cx - r), round(cy - r), round(cx + r), round(cy + r))

    def _corner_one(self, content, layout):
        x, y, h = content[0], content[1], content[3] - content[1]
        cx, cy = x + layout[0] * h, y + layout[1] * h
        r = layout[2] * h * max(self.BADGE_SCALES) / 2
        tx, ty = (round(t * h) for t in self.CORNER_TOL)
        return (max(x, round(cx - r - tx)), max(y, round(cy - r - ty)), round(cx + r + tx), round(cy + r + ty))

    def corner_box(self, content):
        """Screen box around character selection's top-left Nightlord icon (both layouts)."""
        boxes = [self._corner_one(content, c) for c in self.CORNERS]
        return (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))

    def from_badge(self, roi, h):
        """(boss, score, strong) when `roi` (the badge_box picture, BGR) shows a Nightlord badge."""
        tol = max(4, round(0.012 * h))
        return self._match(roi, h, self.BADGE[2], tol, tol, "map badge")

    def from_corner(self, roi, h):
        """(boss, score, strong) when `roi` (the corner_box picture) shows character selection's icon."""
        tx, ty = (max(4, round(t * h)) for t in self.CORNER_TOL)
        full = (0, 0, h * 4, h)  # any picture of height h: boxes only depend on the height
        ux, uy = self.corner_box(full)[:2]
        best = None
        for c in self.CORNERS:
            x1, y1, x2, y2 = self._corner_one(full, c)
            part = roi[y1 - uy:y2 - uy, x1 - ux:x2 - ux]
            hit = self._match(part, h, c[2], tx, ty, "selection icon")
            if hit and (best is None or (hit[2], hit[1]) > (best[2], best[1])):
                best = hit
        return best

    def _match(self, roi, h, size, tol_x, tol_y, what):
        """Best Nightlord icon near the middle of `roi`. Quick: every icon at the usual size first;
        only close candidates at the other sizes."""
        import cv2
        if self._icons is None:
            self._load_icons()
        if not self._icons or roi.size == 0:
            return None
        g = cv2.cvtColor(np.ascontiguousarray(roi[:, :, :3]), cv2.COLOR_BGR2GRAY)
        cx, cy = g.shape[1] / 2, g.shape[0] / 2
        temps = self._templates_for(h, size)
        mid = self.BADGE_SCALES.index(1.0)
        n = len(self.BADGE_SCALES)

        def score(i):
            boss, s, t, mk = temps[i]
            if s > g.shape[0] or s > g.shape[1]:
                return 0.0
            res = np.nan_to_num(cv2.matchTemplate(g, t, cv2.TM_CCOEFF_NORMED, mask=mk), nan=0.0, posinf=0.0, neginf=0.0)
            # only places whose centre is near the expected one
            x0, x1 = max(0, round(cx - s / 2 - tol_x)), round(cx - s / 2 + tol_x) + 1
            y0, y1 = max(0, round(cy - s / 2 - tol_y)), round(cy - s / 2 + tol_y) + 1
            part = res[y0:y1, x0:x1]
            return float(part.max()) if part.size else 0.0
        best = {}
        for j in range(0, len(temps), n):  # templates come in groups of n sizes per icon
            boss = temps[j][0]
            best[boss] = max(best.get(boss, 0.0), score(j + mid))
        top = max(best.values())
        if top < self.BADGE_SCORE - 0.15:
            return None  # nothing like an icon here (the usual case)
        for j in range(0, len(temps), n):
            boss = temps[j][0]
            if best[boss] >= top - 0.15:
                best[boss] = max([best[boss]] + [score(j + k) for k in range(n) if k != mid])
        ranked = sorted(best.items(), key=lambda kv: -kv[1])
        boss, v = ranked[0]
        lead = v - (ranked[1][1] if len(ranked) > 1 else 0.0)
        log.debug("nightlord %s: %s %.3f (lead %.3f)", what, boss, v, lead)
        if v >= self.BADGE_SCORE and lead >= self.BADGE_LEAD:
            return boss, round(v, 3), True
        if v >= self.BADGE_LOW and lead >= self.BADGE_FAR:
            return boss, round(v, 3), False  # weak: the scanner waits for a second read to agree
        if time.time() - self._near_logged.get(what, 0) > 5:  # a near miss: worth a line in the log
            self._near_logged[what] = time.time()
            log.info("%s near miss: %s %.3f, next %s %.3f", what, boss, v, *(ranked[1] if len(ranked) > 1 else (None, 0.0)))
        return None

    def from_icons(self, frame):
        """(boss, score, where) for a whole game picture (tests): the map badge or the selection icon."""
        h, w = frame.shape[:2]
        for box, f, where in ((self.badge_box((0, 0, w, h)), self.from_badge, "map"),
                              (self.corner_box((0, 0, w, h)), self.from_corner, "select")):
            x1, y1, x2, y2 = box
            hit = f(frame[max(0, y1):y2, max(0, x1):x2], h)
            if hit:
                return hit[0], hit[1], where
        return None
