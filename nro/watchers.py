"""What the scanner looks for on each screen, one class per kind of thing, and the switch that
decides the single view to show.

Every scan first asks the pixels which screen this is (cheap, no text):
  * a menu or an item popup is open (frame lines, nro.screens) -> read the weapon name there;
    the map is a tab of the menu, so a menu without a weapon name gets the map badge check;
  * no menu, and a boss health bar is drawn (red bar shape in its fixed slots) -> boss lines;
  * neither -> the map badge (a map over a busy scene can miss the menu check), then
    character selection's corner icon.
Only one view is shown at a time (ViewSwitch); each kind keeps its view for a moment after
its last sighting, so one missed read never blinks a card.
"""
import logging
import threading
import time
from dataclasses import dataclass, field

import cv2
import numpy as np

from . import capture, ocr, settings, stormsigns

log = logging.getLogger(__name__)


@dataclass
class View:
    """What the overlay shows now: kind is "weapon", "nightlord", "bars" or None."""
    kind: object = None
    weapon: object = None
    place: str = None  # weapon: "menu" / "status" / "shop" / "reward"
    skills: list = field(default_factory=list)  # weapon: [(fmg, id)] read in its skill line now (None: not this scan)
    boss: int = None  # nightlord: Nightlord name id
    where: str = None  # nightlord: "map" / "select"
    bars: list = field(default_factory=list)  # bars: [{"id", "x", "y", "top", "anchor", "text"}]

    def key(self):
        """Changes whenever what is drawn would change."""
        if self.kind == "weapon":
            return ("weapon", id(self.weapon), self.place, tuple(self.skills or ()))
        if self.kind == "nightlord":
            return ("nightlord", self.boss, self.where)
        if self.kind == "bars":
            return ("bars", tuple((b["id"], b["x"] // 8, b["y"] // 8, b.get("top", 0) // 8) for b in self.bars))
        return (None,)

    def describe(self):
        if self.kind == "weapon":
            return f"weapon {self.weapon['name']} ({self.place})"
        if self.kind == "nightlord":
            return f"nightlord {self.boss} ({self.where})"
        if self.kind == "bars":
            return f"bars {[(b['id'], b['text']) for b in self.bars]}"
        return "nothing"


class WeaponReader:
    """Reads the weapon name (and its skill line) in the read areas of the open menu or popup."""

    def __init__(self, scanner):
        self.sc = scanner
        self._cache = {}  # read area -> (thumbnail, lines): the same picture is not read twice
        self._held = None  # (weapon, text mask, place) of the name last recognised
        self._last_seen = (None, 0.0)

    def clear(self):
        self._cache.clear()

    def _read_box(self, idx, box, lang, icon=False):
        a = capture.grab(box)
        thumb = a[::4, ::4].mean(axis=2).astype(np.int16)
        prev = self._cache.get(idx)
        if prev is not None and self._same_picture(prev[0], thumb):
            return prev[1], a
        lines = [dict(l, text=ocr.clean(l["text"], lang)) for l in self.sc.engine.read(a, lang, icon=icon)]
        self.sc.stats["ocr"] += 1
        self._cache[idx] = (thumb, lines)
        return lines, a

    @staticmethod
    def _same_picture(t1, t2):
        """Little changed overall, and no spot the size of a character did (龍冰 -> 龍爪 is one character)."""
        if t1.shape != t2.shape:
            return False
        d = np.abs(t1 - t2).astype(np.float32)
        return d.mean() < 1.5 and cv2.blur(d, (6, 6)).max() < 12

    def _text_mask(self, a):
        return a[::2, ::2].max(axis=2) >= self.sc.s["text_brightness"]

    @staticmethod
    def _cut(line, place):
        """In a popup's box, a line touching its left edge: the equipment menu's name, which
        starts further left (a popup's own name starts well inside its box)."""
        return place in ("status", "shop", "reward") and line["x"] <= 1

    @staticmethod
    def same_text(m1, m2):
        """Bright text pixels mostly the same: the same name is still shown."""
        if m1.shape != m2.shape:
            return False
        union = np.logical_or(m1, m2).sum()
        return union > 20 and np.logical_and(m1, m2).sum() / union > 0.55

    @staticmethod
    def boxes_of(place, menu_boxes):
        return {"status": settings.STATUS_BOXES, "shop": settings.SHOP_BOXES,
                "reward": settings.REWARD_BOXES}.get(place, menu_boxes)

    def read(self, content, open_now, lang, menu_boxes):
        """(weapon, place, skills) for the open menu or popup, or (None, None, [])."""
        weapon, place, masks = None, None, {}
        now = time.time()
        # the equipment menu first (its frame check is the surer one; the item grid can look like
        # a popup's frame), then the status page's popup, the shop's and the reward picker's
        for pl in ("menu", "status", "shop", "reward"):
            if pl not in open_now:
                continue
            box = capture.frac_box(content, self.boxes_of(pl, menu_boxes)["weapon"])
            if box[2] - box[0] < 6 or box[3] - box[1] < 6:
                continue
            lines, a = self._read_box((pl, "weapon"), box, lang)
            masks[pl] = self._text_mask(a)
            for line in lines:
                if self._cut(line, pl):
                    continue  # half a name: the other screen's name cut by this box's edge
                hit = self.sc.weapons.find(line["text"])
                if hit:
                    weapon, score = hit
                    place = pl
                    if weapon is not self._last_seen[0] or now - self._last_seen[1] > 1.0:
                        log.info("weapon (%s): %s (%.2f, read %r)", pl, weapon["name"], score, line["text"])
                    self._last_seen = (weapon, now)
                    self._held = (weapon, masks[pl], pl)
                    break
            if weapon is None and self._held and self._held[2] == pl and self.same_text(self._held[1], masks[pl]):
                weapon, place = self._held[0], pl  # a misread while the same name is still on screen
            if weapon is not None:
                break
        if weapon is None:
            self._held = None
            return None, None, []
        skills = []
        if self.sc.s["show"].get("skill", True) and not weapon.get("levels"):  # (items have no skill line)
            bx = self.boxes_of(place, menu_boxes)
            box = capture.frac_box(content, bx["skill"])
            if box[2] - box[0] >= 6 and box[3] - box[1] >= 6:
                lines, _ = self._read_box((place, "skill"), box, lang, icon=True)
                at = {}  # (fmg, id) -> height of the line it was read on
                named = set()  # rows whose name is known: a row's second read (without its icon) can be
                # just the end of the name, and a name of its own (化三光環 -> 光環)
                for line in lines:
                    hits = () if line["y"] in named else self.sc.skills.find_all(line["text"])
                    if hits:
                        named.add(line["y"])
                    for h in hits:
                        # a seal or staff can hold the same spell twice: one line each
                        if h not in at or h[0] == "MagicName" and abs(line["y"] - at[h]) > line["h"]:
                            skills.append(h)
                            at[h] = line["y"]
                # the skill line was grabbed a moment after the name: if the name has changed since
                # (the cursor moved on), this skill line belongs to the next weapon
                wbox = capture.frac_box(content, bx["weapon"])
                if not (place in masks and self.same_text(masks[place], self._text_mask(capture.grab(wbox)))):
                    skills = None
        return weapon, place, skills


class BarWatcher:
    """Boss health bars: their presence and place from pixels on every scan (a thin strip at
    the bars' fixed left end), their names read in a background thread about once a second."""
    PERIOD = 1.0

    def __init__(self, scanner):
        self.sc = scanner
        self.gen = 0  # bumped when the bars are cleared: a name read still running then is dropped
        self.track = []  # [{"bar", "miss", "cand"}]: the name read at each bar's place
        self.unread = set()
        self._last = 0.0
        self._thread = None
        self.seen_at = 0.0  # when bar pixels were last on screen

    def clear(self):
        if self.track:
            self.gen += 1
        self.track = []

    def strip(self, content):
        """Screen box of the column where every bar starts (plus the slots' height)."""
        bb = self.sc.bars.band(content)
        cw = content[2] - content[0]
        x0 = content[0] + round(self.sc.bars.LEFT * cw)
        pad = max(16, round(0.02 * cw))
        return (x0 - pad, bb[1], x0 + max(64, round(0.06 * cw)), bb[3])

    def present(self, content):
        """[(left x, top y, bottom y, loose)] in screen pixels of the bars drawn now (pixels only)."""
        box = self.strip(content)
        img = capture.grab(box)
        found = self.sc.bars.bars(img, box, content)
        if found:
            self.seen_at = time.time()
        return [(box[0] + x, box[1] + t, box[1] + b, loose) for x, t, b, loose in found]

    def view(self, content, px):
        """Bars to show: one per bar on screen, named from the latest reads at its place."""
        near = max(12, round(0.012 * (content[3] - content[1])))
        out = []
        for left, top, bottom, loose in px:
            t = next((o["bar"] for o in self.track if abs(o["bar"]["top"] - top) <= near), None)
            if t is None and loose:
                continue  # above an empty slot, never named: red scenery can fake one
            right = content[2] - (left - content[0]) + 1  # bars are centred
            out.append({"id": t["id"] if t else None, "text": t["text"] if t else "",
                        "x": right, "y": bottom + 2, "top": top, "anchor": "tr"})
        return out

    def poll(self, content, lang):
        """Start a name read in the background if it is time for one."""
        if time.time() - self._last < self.PERIOD or (self._thread and self._thread.is_alive()):
            return
        self._last = time.time()
        self._thread = threading.Thread(target=self._read_names, args=(content, lang, self.gen),
                                        daemon=True, name="bossbars")
        self._thread.start()

    def _read_names(self, content, lang, gen):
        try:
            eng = self.sc.bg_engine()
            box = self.sc.bars.band(content)
            found = self.sc.bars.find(capture.grab(box), eng, lang, box, content)
            for b in found:  # say once which names above bars were not understood
                txt = (b.get("text") or "").strip()
                if b["id"] is None and txt and txt not in self.unread and len(self.unread) < 300:
                    self.unread.add(txt)
                    log.info("boss bar name not matched: %r", txt)
            if gen != self.gen:
                return  # the bars were cleared while this read ran: out of date
            self.track = self._merge(found, content)
        except Exception:
            log.exception("boss bar check failed")

    def _merge(self, found, content):
        """Each bar keeps its boss while it is on screen: a name hidden behind other text keeps
        the last one read there, and a different name must be read twice to switch."""
        near = max(12, round(0.012 * (content[3] - content[1])))
        track, read = [], {b["id"] for b in found}  # bosses moved to another bar switch at once
        for b in found:
            old = next((o for o in self.track if abs(o["bar"]["top"] - b["top"]) <= near), None)
            if b.get("loose") and old is None and b["id"] is None:
                continue
            cand = None
            if old is None:
                if b["id"] is None:
                    continue  # no name read for this bar yet
            elif b["id"] is None or b["id"] == old["bar"]["id"]:
                cand = old["cand"] if b["id"] is None else None
                b = dict(b, id=old["bar"]["id"], text=old["bar"]["text"])
            elif (b["id"] != old["cand"] and old["bar"]["id"] not in read
                  and not any(o["bar"]["id"] == b["id"] for o in self.track)):
                cand = b["id"]  # a new name, read once: wait for a second read
                b = dict(b, id=old["bar"]["id"], text=old["bar"]["text"])
            track.append({"bar": b, "miss": 0, "cand": cand})
        for o in self.track:  # a bar missed by one read keeps its name (no blinking)
            if o["miss"] < 2 and not any(abs(n["bar"]["top"] - o["bar"]["top"]) <= near for n in track):
                track.append(dict(o, miss=o["miss"] + 1))
        return track


class NightlordWatcher:
    """The expedition's Nightlord: the in-run map's badge (a quick check, a few times a second
    while it may be open) and character selection's corner icon (once a second, in its own
    thread). A weak read counts once the next one agrees; two reads without it clear it."""
    BADGE_FAST, BADGE_SLOW, SELECT_PERIOD = 0.35, 1.0, 1.0

    def __init__(self, scanner):
        self.sc = scanner
        self.map = None  # Nightlord on the map's badge now
        self.select = None  # Nightlord on character selection now
        self._weak = {"map": None, "select": None}
        self._miss = {"map": 0, "select": 0}
        self._last = {"map": 0.0, "select": 0.0}
        self._thread = None

    def clear(self, which=("map", "select")):
        for k in which:
            setattr(self, k, None)
            self._weak[k], self._miss[k] = None, 0

    def _take(self, which, hit, label):
        """Apply one read (boss, score, strong) or None to `which`."""
        cur = getattr(self, which)
        weak = hit[0] if hit and not hit[2] else None
        if weak is not None and weak != cur and weak != self._weak[which]:
            self._weak[which] = weak  # a weak read counts once the next read agrees
            return
        self._weak[which] = weak
        if hit:
            self._miss[which] = 0
            if hit[0] != cur:
                log.info("nightlord %s (%s %s)", hit[0], label, hit[1])
            setattr(self, which, hit[0])
        elif cur is not None:
            self._miss[which] += 1
            if self._miss[which] >= 2:  # gone
                setattr(self, which, None)

    def check_map(self, content, fast):
        if time.time() - self._last["map"] < (self.BADGE_FAST if fast else self.BADGE_SLOW):
            return
        self._last["map"] = time.time()
        f = self.sc.nightlord
        self._take("map", f.from_badge(capture.grab(f.badge_box(content)), content[3] - content[1]), "map badge")

    def check_select(self, content):
        if time.time() - self._last["select"] < self.SELECT_PERIOD or (self._thread and self._thread.is_alive()):
            return
        self._last["select"] = time.time()
        f = self.sc.nightlord
        roi = capture.grab(f.corner_box(content))
        self._thread = threading.Thread(target=self._read_select, args=(roi, content[3] - content[1]),
                                        daemon=True, name="nightlord")
        self._thread.start()

    def _read_select(self, roi, h):
        try:
            self._take("select", self.sc.nightlord.from_corner(roi, h), "selection icon")
        except Exception:
            log.exception("nightlord check failed")


class StormWatcher:
    """Feeds the circle timer (nro.timer) with what the screen shows: the DAY banner, and the
    message when a circle starts to close. Pixels only, until a message's frame is on screen."""
    PERIOD = 0.5

    def __init__(self, scanner, clock):
        self.sc, self.clock = scanner, clock
        self.banner, self.message = stormsigns.BannerFinder(), stormsigns.MessageFinder(scanner.gd)
        self._last = 0.0
        self._day = 0  # the last look's banner: it counts once a second look agrees
        self._thread = None

    def _box(self, content, b):
        """A 1080p box as a 1080p-sized picture, whatever the game's resolution."""
        import cv2
        img = capture.grab(self.sc._screens.box(content, b))
        size = (b[2] - b[0], b[3] - b[1])
        return img if img.shape[1::-1] == size else cv2.resize(img, size, interpolation=cv2.INTER_AREA)

    def check(self, content, lang):
        now = time.time()
        if now - self._last < self.PERIOD:
            return
        self._last = now
        day, score = self.banner.find(self._box(content, self.banner.BOX))
        if day and day == self._day:
            self.clock.banner(day, now)
        elif not day and score >= 0.3:
            log.info("day banner near miss: %.2f", score)
        self._day = day
        if day or not any(self.clock.expects(now)) or (self._thread and self._thread.is_alive()):
            return
        img = self._box(content, self.message.BOX)
        rows = self.message.shape(img)
        if rows:
            self._thread = threading.Thread(target=self._read, args=(img, rows, lang, now), daemon=True, name="storm")
            self._thread.start()

    def _read(self, img, rows, lang, now):
        try:
            which = self.message.which(img, rows, self.sc.bg_engine(), lang)
            if which and self.clock.expects(now)[which - 1]:
                self.clock.message(which == 2, now)
        except Exception:
            log.exception("storm message check failed")


class ViewSwitch:
    """Picks the one view to show from what each watcher sees, most specific first:
    a weapon name > the map's Nightlord > boss bars > character selection's Nightlord.
    A weapon or bars view stays a moment after its last sighting (no blinking)."""
    BAR_HOLD = 0.5

    def __init__(self):
        self.view = View()
        self._weapon = (None, 0.0)  # (View, when last seen)
        self._bars = (None, 0.0)

    def decide(self, weapon_view, map_boss, bars_view, select_boss, weapon_hold):
        now = time.time()
        if weapon_view is not None:
            self._weapon = (weapon_view, now)
        if bars_view:
            self._bars = (bars_view, now)
        if self._weapon[0] is not None and (weapon_view is not None or now - self._weapon[1] <= weapon_hold):
            return self._weapon[0]
        self._weapon = (None, 0.0)
        if map_boss is not None:
            return View("nightlord", boss=map_boss, where="map")
        if self._bars[0] is not None and (bars_view or now - self._bars[1] <= self.BAR_HOLD):
            return View("bars", bars=self._bars[0])
        self._bars = (None, 0.0)
        if select_boss is not None:
            return View("nightlord", boss=select_boss, where="select")
        return View()

    def drop_bars(self):
        self._bars = (None, 0.0)
