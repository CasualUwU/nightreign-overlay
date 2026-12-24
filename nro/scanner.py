"""Background thread: find the game, decide which screen it shows, report the one view to draw."""
import logging
import threading
import time

import win32gui

from . import bossbar, capture, data, nightlord, ocr, savefile, screens, settings, timer
from .watchers import BarWatcher, NightlordWatcher, StormWatcher, View, ViewSwitch, WeaponReader

log = logging.getLogger(__name__)


class Scanner(threading.Thread):
    """Calls back (from this thread) with:
        on_start()                       the game was started (or was already open)
        on_game(content_rect or None, foreground: bool)
        on_view(View)                     each scan: the one thing to show (see nro.watchers)
        on_status(text)                   short human-readable state
        on_warning(text)                  something the user should fix (shown once)
        on_boxes_found(dict)              F9 / "find automatically" located the name box
    """
    OPEN_HOLD = 0.5  # a menu counts as open this long after its check last passed
    BAR_QUIET = 0.6  # no badge or selection check while a bar was on screen this recently

    def __init__(self, settings_, gd, get_ocr_lang, callbacks, title_override=None, always=False, save_folder=None):
        super().__init__(daemon=True, name="scanner")
        self.s, self.gd, self.get_lang, self.cb = settings_, gd, get_ocr_lang, callbacks
        self.title_override, self.always = title_override, always
        self.stop_event = threading.Event()
        self.find_event = threading.Event()
        self.engine = None  # text reader of the weapon scans
        self._engine_key = None
        self._bg = None  # separate one-core reader of the background checks (bar names)
        self._bg_lock = threading.Lock()
        self.weapons = self.skills = self.nightlord = self.bars = None
        self._match_key = None
        self._hwnd = None
        self._last_find = self._seen_game = 0.0
        self._dark_since = None
        self._open_at = {"menu": 0.0, "status": 0.0, "shop": 0.0, "reward": 0.0}
        self._screens = screens.ScreenCheck()
        self.reader = WeaponReader(self)
        self.bar_watch = BarWatcher(self)
        self.nl_watch = NightlordWatcher(self)
        self.clock = timer.StormClock()  # the circle timer
        self.storm = StormWatcher(self, self.clock)
        self.save = savefile.SaveWatcher(lambda c: self.clock.save(c, time.time()), save_folder or savefile.FOLDER)
        self.switch = ViewSwitch()
        self._view_key = None
        self.aspect = "16:9"  # shape of the game window, for its own read areas
        self._warned = set()
        self.stats = {"scans": 0, "ocr": 0, "ms": 0.0, "open": 0}

    # ---- setup
    def rebuild_matchers(self):
        self._match_key = None  # next loop rebuilds (after names were re-read)
        self.reader.clear()

    def _ensure(self, lang):
        ek = self.s["text_brightness"]
        if ek != self._engine_key:
            if self.engine:
                self.engine.close()
            self.engine = ocr.make(self.s["text_brightness"])
            self._engine_key = ek
            self.reader.clear()
        mk = (self.s["min_score"], self.gd.version)
        if mk != self._match_key:
            self.weapons = data.WeaponMatcher(self.gd, self.s["min_score"])
            self.skills = data.SkillMatcher(self.gd, self.s["min_score"])
            self.nightlord = nightlord.NightlordFinder(self.gd)
            self.bars = bossbar.BossBars(self.gd)
            self._match_key = mk
            self.reader.clear()
        if isinstance(self.engine, ocr.RapidOcr) and lang not in self.engine.engines:
            self.cb["on_status"]("Loading text recognition model...")
            self.engine.engine(lang)

    def bg_engine(self):
        """One-core reader shared by the background checks (its own lock keeps them in turn)."""
        with self._bg_lock:
            if self._bg is None:
                self._bg = ocr.RapidOcr(threads=1, bright=self.s["text_brightness"])
            return self._bg

    def _window(self):
        if self._hwnd and win32gui.IsWindow(self._hwnd) and win32gui.IsWindowVisible(self._hwnd):
            return self._hwnd
        if time.time() - self._last_find < 1.5:
            return None
        self._last_find = time.time()
        self._hwnd, _ = capture.find_game_window(self.title_override)
        if self._hwnd:
            log.info("game window found: %r", win32gui.GetWindowText(self._hwnd))
        return self._hwnd

    def _find_boxes(self, content, lang, aspect="16:9"):
        """Search the whole game picture once for a weapon name; move the weapon box there."""
        a = capture.grab(content)
        lines = self.engine.read(a, lang, full=True)
        hits = [(l, self.weapons.find(l["text"])) for l in lines]
        hits = [(l, h) for l, h in hits if h]
        if len(hits) != 1:
            self.cb["on_status"]("Couldn't find exactly one weapon name on screen. "
                                 "Open the equipment menu on a weapon and try again.")
            return
        l, (w, _) = hits[0]
        cw, ch = content[2] - content[0], content[3] - content[1]
        pad_x, pad_y = max(l["w"] * 0.35, l["h"] * 3), l["h"] * 0.6
        x1, y1 = max(0, l["x"] - pad_x * 0.3), max(0, l["y"] - pad_y)
        x2, y2 = min(cw, l["x"] + l["w"] + pad_x), min(ch, l["y"] + l["h"] + pad_y)
        box = [x1 / cw, y1 / ch, (x2 - x1) / cw, (y2 - y1) / ch]
        log.info("weapon name found at %s (%s)", [round(v, 4) for v in box], w["name"])
        self.cb["on_boxes_found"]({"weapon": box, "aspect": aspect})

    # ---- main loop
    def run(self):
        period_last = time.time()
        while not self.stop_event.is_set():
            t0 = time.time()
            try:
                period = 1.0 / max(1, int(self.s.get("scan_hz", 10)))
                if not self.s.get("overlay_enabled", True):
                    self._idle(0.3)
                    continue
                hwnd = self._window()
                if not hwnd:  # no game: look for it again in a moment, nothing else runs
                    self.cb["on_status"]("Waiting for the game")
                    if time.time() - self._seen_game > 5:  # closed, not just a moment without its window
                        self.clock.reset()
                        self.save.reset()
                    self._idle(0.5)
                    continue
                if time.time() - self._seen_game > 5:
                    self.cb["on_start"]()
                self._seen_game = time.time()
                fg = self.always or win32gui.GetForegroundWindow() == hwnd
                client = capture.client_rect(hwnd)
                content = capture.content_rect(client)
                self.aspect = capture.aspect_key(client)
                if content[2] - content[0] < 200:  # minimised
                    self._idle(0.5)
                    continue
                self.cb["on_game"](content, fg)
                timed = self.s["show"].get("timer", True)
                if timed and self.s.get("timer", {}).get("read_save", True):
                    self.save.poll()  # also while tabbed out
                if not fg and self.s.get("only_when_game_active", True):
                    time.sleep(0.25)
                    continue
                lang = self.get_lang()
                self._ensure(lang)
                self.cb["on_status"]("Watching")
                if self.find_event.is_set():
                    self.find_event.clear()
                    self._find_boxes(content, lang, self.aspect)
                view = self.scan(content, lang)
                self._publish(view)
                if view.where == "select":
                    self.clock.stop("character selection")
                elif timed and view.kind in (None, "bars"):
                    self.storm.check(content, lang)
                self._count(t0)
                if time.time() - period_last > 60:
                    self._log_stats()
                    period_last = time.time()
            except ocr.OcrError as e:
                log.error("%s", e)
                self._warn_once("ocr", str(e))
                time.sleep(5)
                continue
            except Exception:
                log.exception("scan failed")
                time.sleep(1.0)
                continue
            time.sleep(max(0.0, period - (time.time() - t0)))
        for e in (self.engine, self._bg):
            if e:
                e.close()

    def scan(self, content, lang):
        """One look at the game: which screen is it, and so the one view to show."""
        show = self.s["show"]
        open_now, dark = self._open_screens(content)
        self._check_dark(dark)
        if "menu" not in open_now and time.time() - self.bar_watch.seen_at <= self.BAR_QUIET:
            open_now = set()  # a shop or reward popup never shows with a boss bar: a false alarm
        weapon_view = None
        if open_now and show.get("weapon", True):
            w, place, skills = self.reader.read(content, open_now, lang, settings.boxes_for(self.s, self.aspect))
            if w is not None:
                weapon_view = View("weapon", weapon=w, place=place, skills=skills)
        else:
            self.reader.read(content, (), lang, None)  # forget the held name
        nl_on = show.get("nightlord", True)
        # A popup check can fire on plain gameplay (it leans towards "open": that only costs a text
        # read), so only the menu itself or a weapon actually read counts as covering the screen.
        menu = "menu" in open_now
        covered = menu or weapon_view is not None
        quiet = time.time() - self.bar_watch.seen_at > self.BAR_QUIET  # no bar on screen just now
        # boss bars: pixels every scan, names in the background
        px = []
        if not covered and show.get("boss_bars", True):
            px = self.bar_watch.present(content)
            if px:
                self.bar_watch.poll(content, lang)
                quiet = False
        elif covered:
            self.switch.drop_bars()
        if weapon_view is not None or not nl_on:
            self.nl_watch.clear(("map",) if nl_on else ("map", "select"))
        else:
            # the map: a tab of the menu (checked often then), or a map the menu check missed; never
            # while a bar is on screen (a fight is not the map)
            if menu:
                self.nl_watch.check_map(content, fast=True)
            elif quiet:
                self.nl_watch.check_map(content, fast=self.nl_watch.map is not None)
            else:
                self.nl_watch.clear(("map",))
            if not menu and quiet and self.nl_watch.map is None:
                self.nl_watch.check_select(content)
            elif menu or not quiet:
                self.nl_watch.clear(("select",))
        if not px and not covered and time.time() - self.bar_watch.seen_at > 5:
            self.bar_watch.clear()  # the fight is over: names are read afresh next time
        bars_view = self.bar_watch.view(content, px) if px else []
        hold = max(0.25, self.s["card"].get("hide_delay", 0.25))
        return self.switch.decide(weapon_view, self.nl_watch.map if nl_on else None, bars_view,
                                  self.nl_watch.select if nl_on else None, hold)

    def _publish(self, view):
        key = view.key()
        if key != self._view_key:
            self._view_key = key
            log.info("view: %s", view.describe())
        self.cb["on_view"](view)

    def _idle(self, secs):
        self.cb["on_game"](None, False)
        self._publish(View())
        self.stop_event.wait(secs)

    def reads(self, content, kind, place=None):
        """[(screen box, share a card may cover)] that matter while a card of this kind shows (see
        CardWindow.show_card). place: which menu or popup a weapon card is for. Measured on
        screenshots: the menu check doesn't mind a tenth being covered; popups and text must stay clear."""
        at = lambda b: self._screens.box(content, b)
        part, none = 0.1, 0.0
        if kind == "weapon":
            boxes = self.reader.boxes_of(place, settings.boxes_for(self.s, self.aspect))
            check = {"menu": ["MENU"], "status": ["MENU", "STATUS"]}.get(place, ["POPUP"])
            return ([(at(getattr(self._screens, c)), part if c == "MENU" else none) for c in check] +
                    [(capture.frac_box(content, b), none) for b in boxes.values()])
        out = []
        if kind in ("nightlord", "timer") and self.nightlord:
            out += [self.nightlord.badge_box(content), self.nightlord.corner_box(content)]
        if kind in ("bars", "timer") and self.bars:
            out += [self.bar_watch.strip(content), *self.bars.name_boxes(content),
                    at(self.storm.banner.BOX), at(self.storm.message.BOX)]
        return [(at(self._screens.MENU), part), (at(self._screens.POPUP), none)] + [(b, none) for b in out]

    def _open_screens(self, content):
        """({"menu", "status", "shop", "reward"} open now, picture black?) from the menus' frame lines."""
        now = time.time()
        sc = self._screens
        a = capture.grab(sc.box(content, sc.MENU))
        b = capture.grab(sc.box(content, sc.POPUP))
        if sc.menu_score(a) >= sc.MENU_MIN:
            self._open_at["menu"] = now
            # the status page (a menu tab, also showing teammates) has its own weapon popup
            score, x = sc.popup_where(capture.grab(sc.box(content, sc.STATUS)), sc.STATUS)
            if score >= sc.POPUP_MIN and abs(x - sc.STATUS_X) <= 4:
                self._open_at["status"] = now
        score, x = sc.popup_where(b)
        if score >= sc.POPUP_MIN:
            self._open_at["shop" if x < sc.REWARD_X else "reward"] = now
        self.stats["open"] += any(now - t < 0.01 for t in self._open_at.values())
        return ({k for k, t in self._open_at.items() if now - t < self.OPEN_HOLD},
                a.max() < 12 and b.max() < 12)

    # ---- bookkeeping
    def _count(self, t0):
        self.stats["scans"] += 1
        self.stats["ms"] += (time.time() - t0) * 1000

    def _log_stats(self):
        n = max(1, self.stats["scans"])
        log.info("stats: %d scans (%d with a menu open), %d OCR runs, avg %.1f ms", n, self.stats["open"],
                 self.stats["ocr"], self.stats["ms"] / n)
        self.stats = {"scans": 0, "ocr": 0, "ms": 0.0, "open": 0}

    def _check_dark(self, dark):
        """All-black captures for a long time usually mean exclusive fullscreen, which screen
        capture cannot see."""
        if not dark:
            self._dark_since = None
            return
        self._dark_since = self._dark_since or time.time()
        if time.time() - self._dark_since > 20:
            self._warn_once("dark", "The game screen can't be captured (it looks black). "
                                    "Set the game to Borderless Windowed or Windowed in its graphics settings.")

    def _warn_once(self, k, text):
        if k not in self._warned:
            self._warned.add(k)
            self.cb["on_warning"](text)
