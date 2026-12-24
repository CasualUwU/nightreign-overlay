"""Boss health bars: find each bar on screen and the boss named above it, so a line
with that boss's negation and resistances can be drawn right under it.

The bars are found by their look, not by their text: a thin red bar, about 10 px tall
at 1080p, that starts at the same x every time and is centred on the screen (so its
right end mirrors its left start). Only then is the name above each bar read; a name
covered by other text gives a bar with no id, which the scanner fills in from the
boss it saw in that spot before.

A group of enemies that shares one bar (an evergaol trio) has one group name, and one
line is shown for it; several bars (several bosses at once) get one line each.
The name -> stats link is the game's own: NpcName 9CCCCxxx belongs to character CCCC.
"""
import difflib
import logging
import re

import numpy as np

from . import data

log = logging.getLogger(__name__)


def red_mask(img):
    """Pixels of the bar's red fill (dark red inside, light red at its lower edge)."""
    a = img.astype(np.int16)
    b, g, r = a[..., 0], a[..., 1], a[..., 2]
    return (r >= 70) & (r - g >= 35) & (r - b >= 45)


class BossBars:
    BAND = (0.12, 0.45, 0.88, 0.97)  # fractions of the game picture searched for bars
    # The game draws its boss bars in fixed places (measured at 1080p): every bar starts at
    # x 461, is about 10 px tall, and they stack upwards from a lowest bar whose top is at
    # y 857, 91 px apart. Anything red elsewhere (fire, blood, a red boss) is not a bar.
    LEFT = 461 / 1920  # of the picture width
    TOP0, STEP = 857 / 1080, 91 / 1080  # of the picture height
    SLOTS = 5
    HEIGHT = 11 / 1080

    def __init__(self, gd, min_score=0.8):
        self.gd = gd
        m = data.NameMatcher(gd, min_score, fmgs=("NpcName",))
        # every id of a name (NameMatcher keeps one), and only ids with stats: a name used by a
        # stat-less entry first (a merchant, a group) and a real boss later still counts
        names = {}
        for l in gd.available_languages():
            for i, txt in gd.text(l).get("NpcName", {}).items():
                k = data.key(txt)
                if k and gd.npc_stats(i) and ("NpcName", int(i)) not in names.get(k, []):
                    names.setdefault(k, []).append(("NpcName", int(i)))
        m.names = names
        m.find_all.cache_clear()
        m.buckets = data._bucket(m.names)
        self.names = m

    def band(self, content):
        x, y, x2, y2 = content
        w, h = x2 - x, y2 - y
        fx, fy, fx2, fy2 = self.BAND
        return (x + round(fx * w), y + round(fy * h), x + round(fx2 * w), y + round(fy2 * h))

    def name_boxes(self, content):
        """Where each bar's name is written, just above it."""
        x, y, w, h = content[0], content[1], content[2] - content[0], content[3] - content[1]
        tops = [y + (self.TOP0 - k * self.STEP) * h for k in range(self.SLOTS)]
        return [(round(x + self.LEFT * w), round(t - 40 / 1080 * h), round(x + (self.LEFT + 0.32) * w), round(t))
                for t in tops]

    # ---- the bars themselves ----------------------------------------------------

    def bars(self, img, band_box, content):
        """[(left x, top y, bottom y, loose)] of the red bars in the band picture (band pixels)."""
        cw, ch = content[2] - content[0], content[3] - content[1]
        s = ch / 1080
        m = red_mask(img)
        # red from the bar's start on: short, so a nearly empty bar still counts
        run, gap = max(6, round(12 * s)), max(3, round(6 * s))
        x0, tol = content[0] + round(self.LEFT * cw) - band_box[0], max(4, round(0.004 * cw))
        lo, hi = max(gap + 1, x0 - tol), min(m.shape[1] - run, x0 + tol + 1)
        tops = [content[1] + (self.TOP0 - k * self.STEP) * ch - band_box[1] for k in range(self.SLOTS)]
        if hi <= lo:
            return []
        c = np.concatenate([np.zeros((m.shape[0], 1), np.int32), np.cumsum(m, axis=1, dtype=np.int32)], axis=1)
        xs = np.arange(lo, hi)
        inside = (c[:, xs + run] - c[:, xs]) >= 0.9 * run  # red from here on
        ok = inside & ((c[:, xs] - c[:, xs - gap]) <= 0.3 * gap)  # and not red just before
        cap = img[:, :, :3].min(axis=2) >= 140  # the fill's own left end: a bright, near-white edge
        capped = inside & (cap[:, xs - 1] | cap[:, xs - 2])
        # Each slot is judged on its own rows (the bar is drawn at a fixed place and height):
        # red scenery right above or below a bar (a fire demon, a red-lit screen) can't join it.
        out, hb = [], self.HEIGHT * ch
        for k, top in enumerate(tops):
            y1, y2 = max(0, round(top + 0.15 * hb)), min(m.shape[0], round(top + 0.85 * hb))
            if y2 <= y1:
                continue
            d = max(2, round(3 * s))
            above = range(max(0, round(top) - 2 * d), max(0, round(top) - d))
            below = range(min(m.shape[0], round(top + hb) + d), min(m.shape[0], round(top + hb) + 2 * d))
            # a white edge exactly as tall as the slot is the bar's own: red scenery can't hide it
            edge = capped[y1:y2].sum(axis=0) * ~(capped[above].any(axis=0) | capped[below].any(axis=0))
            if edge.max() >= 0.8 * (y2 - y1):
                out.append((k, int(xs[np.argmax(edge)]), round(top), round(top + hb)))
                continue
            # without it (washed out by the scene), the bar must stand out from the red around it
            rows = [int(xs[np.argmax(ok[y])]) for y in range(y1, y2) if ok[y].any()]
            if len(rows) < 0.6 * (y2 - y1):
                continue
            x = int(np.median(rows))
            if sum(abs(r - x) <= 2 for r in rows) < 0.6 * (y2 - y1):
                continue  # a bar's start is one straight edge
            # and the bar is a thin band: red going on both above and below it is a red area
            if any(ok[y].any() for y in above) and any(ok[y].any() for y in below):
                continue
            out.append((k, x, round(top), round(top + hb)))
        # bars fill the slots from the lowest one up, but when the bosses below die the game
        # leaves the others where they were: a bar above an empty slot is "loose", kept only
        # if it was on screen already or its boss's name is read (red scenery can fake one)
        slots, keep, gap = {o[0]: o for o in out}, [], False
        for k in range(len(tops)):
            if k not in slots:
                gap = True
                continue
            keep.append(slots[k][1:] + (gap,))
        return sorted(keep, key=lambda b: b[1])

    # ---- the names above them ---------------------------------------------------

    def match(self, text):
        """(fmg, id) of a boss name in an OCR line, also when other text ran into it."""
        if len(data.key(text)) < 2:
            return None
        hit = self.names.find(text)
        if hit:
            return hit
        parts = [p for p in re.split(r"[\s:：,，.。/|]+", text) if p != text and len(data.key(p)) >= 2]
        for part in parts:
            hit = self.names.find(part)
            if hit:
                return hit
        for part in [text] + parts:
            hit = self.loose(part)
            if hit:
                return hit
        return None

    def strict(self, text):
        """match() for a read made without the text finder: junk is likelier, so short reads
        and only-roughly-similar names don't count, and the winner must be clearly ahead."""
        k = data.key(text)
        if len(k) < 3:
            return None
        if k in self.names.names:
            return self.names.names[k][0]
        return self.loose(text, least=0.6 if len(k) >= 4 else 0.7, margin=0.15)

    @staticmethod
    def _score(k, n):
        """How alike a read and a name are; a read with junk after the name ("死亡儀式鳥ーン")
        is also compared by its start."""
        r = difflib.SequenceMatcher(None, k, n).ratio() if abs(len(n) - len(k)) <= max(1, len(k) // 3) else 0.0
        if len(n) >= 4 and len(k) > len(n):
            r = max(r, difflib.SequenceMatcher(None, k[:len(n)], n).ratio())
        return r

    def loose(self, text, least=0.6, margin=0.1):
        """A boss name with a letter or two misread: the clearly closest one, if any."""
        k = data.key(text)
        if len(k) < 3:
            return None
        scored = sorted(((self._score(k, n), n) for n in self.names.names), reverse=True)
        if not scored or scored[0][0] < least:
            return None
        hit = self.names.names[scored[0][1]][0]
        char = (hit[1] // 1000) % 10000
        rival = next((sc for sc, n in scored[1:] if any((h[1] // 1000) % 10000 != char for h in self.names.names[n])), 0)
        return hit if scored[0][0] - rival >= margin else None

    @staticmethod
    def clean(text, lang):
        """Kana in a read of a non-Japanese game is the reader's noise (it knows several scripts)."""
        return text if (lang or "").startswith("ja") else re.sub(r"[\u3040-\u30ff\uff66-\uff9f]+", "", text)

    @staticmethod
    def _whiten(a):
        """Names are drawn in near-white; keep only what is whiter than the world around them
        (the darkest channel is high only for white / grey), as white text on black."""
        m = a[:, :, :3].min(axis=2).astype(np.float32)
        floor = max(110.0, float(np.percentile(m, 60)))
        g = np.clip((m - floor) * (255.0 / max(1.0, 255.0 - floor)) * 1.5, 0, 255).astype(np.uint8)
        return np.ascontiguousarray(np.dstack([g, g, g]))

    def name_above(self, img, engine, lang, x0, top, s, cw):
        """(id, text) of the name written just above a bar, or (None, "")."""
        y1, y2 = max(0, top - round(52 * s)), max(0, top - 1)
        x1, x2 = max(0, x0 - round(24 * s)), min(img.shape[1], x0 + round(0.32 * cw))
        if y2 - y1 < 8 or x2 - x1 < 20:
            return None, ""
        best, seen = None, []
        pad = max(8, round(16 * s))  # text right at a crop's edge is often missed
        crop = np.pad(img[y1:y2, x1:x2], ((pad, pad), (pad, pad), (0, 0)), mode="edge")
        for l in engine.read(np.ascontiguousarray(crop), lang, full=True):
            l = dict(l, text=self.clean(l["text"], lang))
            hit = self.match(l["text"])
            seen.append(l["text"])
            if hit and (best is None or l["y"] + l["h"] > best[0]):
                best = (l["y"] + l["h"], hit[1], l["text"])  # the lowest name: the one on this bar
        if best is None and hasattr(engine, "rec"):
            # the text finder misses pale names over a bright world; the name always sits in
            # the same strip just above its bar, so read that strip as one line
            sy1, sy2 = max(0, top - round(32 * s)), max(0, top - round(2 * s))
            sx1, sx2 = max(0, x0 - round(4 * s)), min(img.shape[1], x0 + round(0.32 * cw))
            strip = np.pad(img[sy1:sy2, sx1:sx2], ((pad // 2, pad // 2), (pad, pad), (0, 0)), mode="edge")
            for a in (strip, self._whiten(strip)):
                txt = self.clean(engine.rec(a, lang), lang)
                hit = self.strict(txt)
                if hit:
                    return hit[1], txt
                seen.append(txt)
        return (best[1], best[2]) if best else (None, " / ".join(t for t in seen if t))

    def find(self, img, engine, lang, band_box, content):
        """Bars in `img` (the band, BGR) -> [{"id" (None: name unread), "x", "y", "top", "anchor", "text"}],
        in screen pixels: x is the bar's right end, y just under the bar, top its top edge."""
        cw, s = content[2] - content[0], (content[3] - content[1]) / 1080
        found = []
        for x0, top, bottom, loose in self.bars(img, band_box, content):
            nid, text = self.name_above(img, engine, lang, x0, top, s, cw)
            left = band_box[0] + x0
            right = content[2] - (left - content[0]) + 1  # bars are centred
            found.append({"id": nid, "x": right, "y": band_box[1] + bottom + 2, "top": band_box[1] + top,
                          "anchor": "tr", "text": text, "loose": loose})
        return found
