"""The running app: tray icon, scanner thread, overlay windows, settings window."""
import ctypes
import json
import os
import logging
import sys
import time
import winreg
from pathlib import Path

from PySide6.QtCore import QObject, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import APP_ID, APP_NAME, card, gamefiles, i18n, paths, settings
from .data import GameData
from .i18n import tr
from .overlay_window import BoxesWindow, CardWindow, Hotkeys
from .scanner import Scanner
from .updates import Updater, restart
from .update_popup import UpdatePopup
from .watchers import View

log = logging.getLogger(__name__)
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

class _Bridge(QObject):
    """Scanner thread -> GUI thread (queued signals)."""
    started = Signal()
    game = Signal(object, bool)
    view = Signal(object)
    status = Signal(str)
    warning = Signal(str)
    boxes = Signal(dict)


class NameReader(QThread):
    progress = Signal(int, str)
    done = Signal(bool, str)

    def __init__(self, game_dir):
        super().__init__()
        self.game_dir = game_dir

    def run(self):
        try:
            n = gamefiles.extract(self.game_dir, progress=lambda p, m: self.progress.emit(p, m))
            self.done.emit(True, tr("Read names in {n} languages from the game.").format(n=n))
        except Exception as e:
            log.exception("reading names failed")
            self.done.emit(False, str(e))


def make_icon(dot=False):
    ico = paths.RES / "icon.ico"
    icon = QIcon(str(ico)) if ico.exists() else QIcon()
    if dot:  # an update is available
        pm = icon.pixmap(64, 64)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor("#16130f"), 4))
        p.setBrush(QColor("#8fd46b"))
        p.drawEllipse(36, 36, 25, 25)
        p.end()
        icon = QIcon(pm)
    return icon


class Controller(QObject):
    settings_changed = Signal()   # settings window refreshes itself
    status_changed = Signal(str)
    names_progress = Signal(int, str)
    names_done = Signal(bool, str)
    boxes_found = Signal()
    _save_later = Signal()  # save the settings, from any thread

    def __init__(self, args):
        super().__init__()
        self.args = args
        self.s = settings.load()
        self.gd = GameData()
        self.game_dir = self._find_game_dir()
        self.status = tr("Starting")
        self.content = None
        self.foreground = False
        self.view = View()  # the one thing the scanner says to show
        self.view_at = 0.0  # when the scanner last said so
        self._sticky = (None, None, None)  # (weapon, skill id, spell ids) read on screen
        self.drawn = {}  # window -> what it shows now
        self.reader = None
        self.settings_window = None
        self.show_boxes = False
        i18n.set_ui_language(self.display_language())

        self.card_win = CardWindow()
        self.boss_win = CardWindow()
        self.bar_wins = [CardWindow() for _ in range(4)]
        self.timer_win = CardWindow()
        for w, t in [(self.card_win, "weapon"), (self.boss_win, "nightlord"), (self.timer_win, "circle timer")] + [(w, "boss line") for w in self.bar_wins]:
            w.setWindowTitle(f"{APP_NAME} - {t}")  # not shown anywhere; tells the cards apart in tests
        self.boxes_win = BoxesWindow()
        self.hotkeys = Hotkeys()
        self.hotkeys.triggered.connect(self._on_hotkey)

        b = self.bridge = _Bridge()
        b.started.connect(self._on_game_start)
        b.game.connect(self._on_game)
        b.view.connect(self._on_view)
        b.status.connect(self._on_status)
        b.warning.connect(self._on_warning)
        b.boxes.connect(self._on_boxes_found)
        self.scanner = Scanner(self.s, self.gd, self.ocr_language, {
            "on_start": b.started.emit, "on_game": b.game.emit, "on_view": b.view.emit,
            "on_status": b.status.emit, "on_warning": b.warning.emit, "on_boxes_found": b.boxes.emit,
        }, title_override=args.window, always=args.always)

        self._save_timer = QTimer(self, singleShot=True, interval=400, timeout=self._save)
        self._tick = QTimer(self, interval=1000, timeout=self.render)
        self.updates = Updater(self.s, self._save_later.emit, self)
        self.update_popup = UpdatePopup(self.updates)
        self._offer_update = False  # the game has just started: offer an update once the check is back
        self._save_later.connect(self._save_timer.start)
        self._build_tray()
        self.updates.changed.connect(self._show_update)
        self.updates.ready.connect(self.restart_updated)
        self.apply(save=False)

    # ------------------------------------------------------------ languages / game
    def display_language(self):
        return i18n.resolve(self.s.get("language"))

    def game_language(self):
        return gamefiles.steam_language(self.game_dir)

    def ocr_language(self):
        """Reading model: always automatic, from the language Steam runs the game in."""
        return self.game_language() or self.display_language()

    def _find_game_dir(self):
        d = self.s.get("game_dir")
        if d and gamefiles.is_game_dir(d):
            return d
        g = gamefiles.find_game_dir()
        return str(g) if g else None

    def set_game_dir(self, d):
        if not gamefiles.is_game_dir(d):
            return False
        self.s["game_dir"] = str(d)
        self.game_dir = str(d)
        self.changed()
        self.read_names()
        return True

    # ------------------------------------------------------------ startup
    def start(self):
        self.scanner.start()
        self.updates.start()
        self._tick.start()  # 50 ms with the game open, 1 s without (_on_game)
        if self.game_dir and not gamefiles.names_are_current(self.game_dir):
            self.read_names()
        first = not self.s.get("first_run_done")
        if first:
            self.s["first_run_done"] = True
            self._save()
        if first or not self.game_dir:
            self.open_settings("game" if not self.game_dir else "general", welcome=first)
        elif not self.args.background:
            self.open_settings()

    def read_names(self):
        if not self.game_dir or (self.reader and self.reader.isRunning()):
            return
        self._on_status(tr("Reading item names from the game..."))
        self.reader = NameReader(self.game_dir)
        self.reader.progress.connect(self.names_progress)
        self.reader.done.connect(self._names_done)
        self.reader.start()

    def _names_done(self, ok, msg):
        if ok:
            card.reload_icons()
            self.gd.reload_texts()
            self.scanner.rebuild_matchers()
            self.drawn = {}
        else:
            self.tray.showMessage(APP_NAME, tr("Couldn't read names from the game: ") + msg,
                                  QSystemTrayIcon.Warning, 8000)
        self.names_done.emit(ok, msg)

    # ------------------------------------------------------------ tray
    def _build_tray(self):
        self.tray = QSystemTrayIcon(make_icon(), self)
        self.tray.setToolTip(APP_NAME)
        m = self.menu = QMenu()
        self.act_settings = QAction(m, triggered=lambda: self.open_settings())
        self.act_enabled = QAction(m, checkable=True, toggled=self._set_enabled)
        self.act_quit = QAction(m, triggered=self.quit)
        self.act_update = QAction(m, triggered=lambda: self.open_settings("about"), visible=False)
        m.addAction(self.act_update)
        m.addAction(self.act_settings)
        m.addAction(self.act_enabled)
        m.addSeparator()
        m.addAction(self.act_quit)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(
            lambda r: self.open_settings() if r in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick) else None)
        self._retranslate_tray()
        self.tray.show()

    def _retranslate_tray(self):
        self.act_settings.setText(tr("Settings..."))
        self.act_enabled.setText(tr("Show overlay"))
        self.act_quit.setText(tr("Quit"))
        self.act_enabled.blockSignals(True)
        self.act_enabled.setChecked(self.s.get("overlay_enabled", True))
        self.act_enabled.blockSignals(False)
        self._show_update()

    def _show_update(self):
        """A dot on the tray icon and a line in its menu; the pop-up only when the game has just started."""
        rel = self.updates.available
        self.act_update.setVisible(bool(rel))
        if rel:
            self.act_update.setText(tr("Update to {version}...").format(version=rel.version))
        self.tray.setIcon(make_icon(dot=bool(rel)))
        self._offer()

    def _offer(self):
        if self._offer_update and self.content and self.updates.state != "checking":
            self._offer_update = False
            if self.updates.available:
                self.update_popup.offer(self.content)

    def _set_enabled(self, on):
        self.s["overlay_enabled"] = bool(on)
        self.changed()

    def _on_hotkey(self, name):
        if name == "toggle":
            self._set_enabled(not self.s.get("overlay_enabled", True))
            self.tray.showMessage(APP_NAME, tr("Overlay on") if self.s["overlay_enabled"] else tr("Overlay off"),
                                  self.tray.icon(), 1200)

    # ------------------------------------------------------------ settings
    def open_settings(self, page=None, welcome=False):
        from .settings_ui import SettingsWindow
        if self.settings_window is None:
            self.settings_window = SettingsWindow(self)
        w = self.settings_window
        if page:
            w.go(page)
        if welcome:
            w.show_welcome()
        w.showNormal()
        w.raise_()
        w.activateWindow()

    def changed(self):
        """Called whenever a setting was edited (from the settings window or the tray)."""
        self.apply()

    def apply(self, save=True):
        lang = self.display_language()
        i18n.set_ui_language(lang)
        QApplication.setFont(i18n.font("Segoe UI"))  # the clear CJK font for this language
        self._retranslate_tray()
        ok = self.hotkeys.set("toggle", self.s.get("hotkey_toggle", ""))
        self.hotkey_ok = ok
        self._set_autostart(self.s.get("start_with_windows", False))
        self.drawn = {}  # redraw with the new settings
        self.render()
        self._update_boxes()
        if save:
            self._save_timer.start()
        self.settings_changed.emit()

    def _save(self):
        try:
            settings.save(self.s)
        except Exception:
            log.exception("saving settings failed")

    def _set_autostart(self, on):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_ALL_ACCESS) as k:
                if on:
                    winreg.SetValueEx(k, APP_ID, 0, winreg.REG_SZ, paths.exe_command())
                else:
                    try:
                        winreg.DeleteValue(k, APP_ID)
                    except FileNotFoundError:
                        pass
        except OSError:
            log.exception("autostart setting failed")

    def find_boxes(self):
        self.scanner.find_event.set()
        self._on_status(tr("Switch to the game with a weapon selected in the equipment menu..."))

    def set_show_boxes(self, on):
        self.show_boxes = on
        self._update_boxes()

    # ------------------------------------------------------------ scanner events
    def _on_status(self, text):
        text = tr(text)
        if text != self.status:
            self.status = text
            self.tray.setToolTip(f"{APP_NAME} - {text}")
            self.status_changed.emit(text)

    def _on_warning(self, text):
        log.warning(text)
        self.tray.showMessage(APP_NAME, tr(text), QSystemTrayIcon.Warning, 10000)

    def _on_game_start(self):
        if self.s.get("check_updates", True):
            self._offer_update = True
            self.updates.game_started()

    def _on_game(self, content, fg):
        changed = content != self.content
        refocus = fg != self.foreground
        if refocus and content is not None:
            log.info("game %s", "active again" if fg else "not the active window")
        self.content, self.foreground = content, fg
        self._offer()
        if changed:
            self._update_boxes()
            self.drawn = {}  # the game moved: every card goes to its new place
        # the card timer never stops (a missed restart would leave cards stale): with no game it
        # just ticks once a second instead of 20 times
        want = 1000 if content is None else 50
        if self._tick.interval() != want:
            self._tick.setInterval(want)
        if not self._tick.isActive():
            self._tick.start()
        self.render()

    def _on_view(self, view):
        self.view, self.view_at = view, time.time()
        self.render()

    def _on_boxes_found(self, found):
        aspect = found.get("aspect", "16:9")
        b = settings.boxes_for(self.s, aspect)
        old = b["weapon"]
        new = found["weapon"]
        # keep the skill box where it was relative to the weapon name
        dx, dy = new[0] - old[0], new[1] - old[1]
        b = {"weapon": new, "skill": [b["skill"][0] + dx, b["skill"][1] + dy, b["skill"][2], b["skill"][3]]}
        if aspect == "16:9":
            self.s["boxes"] = b
        else:
            self.s.setdefault("boxes_by_aspect", {})[aspect] = b
        self._on_status(tr("Found the weapon name; read areas updated."))
        self.changed()
        self.boxes_found.emit()

    # ------------------------------------------------------------ drawing
    def _overlay_allowed(self):
        s = self.s
        return (self.content is not None and s.get("overlay_enabled", True)
                and (self.foreground or not s.get("only_when_game_active", True)))

    def render(self):
        """Show the one view the scanner chose; every other card is hidden. A scanner that has
        said nothing for 2 s (stuck or stopped) hides everything."""
        v = self.view
        kind = v.kind if self._overlay_allowed() and time.time() - self.view_at < 2.0 else None
        show = self.s["show"]
        if kind == "weapon" and not show.get("weapon", True):
            kind = None
        if kind == "nightlord" and not show.get("nightlord", True):
            kind = None
        if kind == "bars" and not show.get("boss_bars", True):
            kind = None
        self._draw_weapon(v if kind == "weapon" else None)
        self._draw_boss(v if kind == "nightlord" else None)
        self._draw_bars(v.bars if kind == "bars" else [])
        # the timer goes along with every other card
        on = show.get("timer", True) and self._overlay_allowed()
        self._draw_timer(self.scanner.clock.phase(time.time()) if on else None)

    def _put(self, win, key, draw):
        """Show `win` with what draw() makes, unless it already shows `key`; key None hides it."""
        if key is None:
            if win.isVisible():
                win.hide()
            self.drawn.pop(win, None)
            return False
        if self.drawn.get(win) == key and win.isVisible():
            return False
        self.drawn[win] = key
        draw()
        return True

    def _draw_weapon(self, v):
        if v is None:
            if self.card_win.isVisible():
                log.info("card hidden")
            self._put(self.card_win, None, None)
            return
        w = v.weapon
        # the skill / spells read for this weapon stay until another weapon is selected: a line
        # misread for one scan must not change (and redraw) the card
        if self._sticky[0] is not w:
            self._sticky = (w, None, None)
        if v.skills:
            sk = next((i for f, i in v.skills if f == "ArtsName"), None)
            sp = [i for f, i in v.skills if f == "MagicName"]
            held = self._sticky[2] or []
            missed = len(sp) < len(held) and set(sp) <= set(held)  # one of the same spells wasn't read this time
            self._sticky = (w, sk if sk is not None else self._sticky[1], held if missed else sp)
        skill_id = self._sticky[1]  # the skill on screen: a weapon can come with another one than its usual
        spells = self._sticky[2] if w.get("catalyst") else None
        key = (id(w), skill_id, tuple(spells or ()), self.content, v.place)

        def draw():
            model = card.build_model(w, self.gd, self.display_language(), self.s["show"], spells=spells,
                                     skill_id=skill_id)
            self._show(self.card_win, model, self.s["card"], menu=v.place)  # the shop uses the same spot
            log.info("card shown: %s", model.key)
        self._put(self.card_win, key, draw)

    def _show(self, win, model, place, anchor="tl", kind="weapon", menu=None):
        x, y, x2, y2 = self.content
        h = y2 - y
        cx = x + round(place["x"] * (x2 - x))
        cy = y + round(place["y"] * h)
        win.show_card(model, self.s["style"], self.s["show"], h / 1080 * place.get("scale", 1.0), cx, cy,
                      self.content, anchor, self.scanner.reads(self.content, kind, menu))

    def _draw_timer(self, phase):
        t, lang = self.s["timer"], self.display_language()
        key = (phase, self.content, lang, json.dumps(t, sort_keys=True)) if phase else None
        self._put(self.timer_win, key, lambda: self._show(
            self.timer_win, card.build_timer_model(phase, lang), {**t, "x": t["right"], "y": t["bottom"]}, "br", "timer"))

    def _draw_bars(self, bars):
        """One line under (or above) each boss health bar whose boss has stats."""
        lang = self.display_language()
        k = (self.content[3] - self.content[1]) / 1080 if self.content else 1.0
        bl = self.s["bar_line"]  # under or above the bar, lined up with its right end
        for i, win in enumerate(self.bar_wins):
            b = bars[i] if i < len(bars) else None
            st = self.gd.npc_stats(b["id"]) if b and b["id"] else None
            if not st:
                self._put(win, None, None)
                continue
            if bl.get("place") == "above" and "top" in b:
                x, y, anchor = b["x"], b["top"] - round(3 * k), "br"
            else:
                x, y, anchor = b["x"], b["y"], "tr"

            def draw(win=win, st=st, b=b, x=x, y=y, anchor=anchor):
                model = card.build_bar_model(st, lang, (b["id"] // 1000) % 10000)
                win.show_card(model, self.s["style"], self.s["show"], k * bl.get("scale", 0.85), x, y,
                              self.content, anchor, self.scanner.reads(self.content, "bars"))
            self._put(win, (b["id"], x, y, anchor, self.content, lang), draw)

    def _draw_boss(self, v):
        b = self.gd.boss(v.boss) if v is not None else None
        if b is None:
            if self.boss_win.isVisible():
                log.info("nightlord card hidden")
            self._put(self.boss_win, None, None)
            return
        bc = self.s["boss_card"]
        key = (id(b), v.where, self.content, self.display_language(), json.dumps(bc, sort_keys=True))

        def draw():
            model = card.build_boss_model(b, self.gd, self.display_language())
            spot = bc["map"]  # one spot: on the map and on character selection alike
            self._show(self.boss_win, model, {"x": spot["cx"], "y": spot["y"], "scale": bc.get("scale", 1.0)}, "tc", "nightlord")
            log.info("nightlord card shown: %s (%s)", model.key, v.where)
        self._put(self.boss_win, key, draw)

    def _update_boxes(self):
        if not (self.show_boxes and self.content):
            self.boxes_win.hide()
            return
        b = dict(settings.boxes_for(self.s, self.scanner.aspect))
        if not self.s["show"].get("skill", True):
            b.pop("skill", None)
        self.boxes_win.show_boxes(self.content, b, {"weapon": tr("Weapon name"), "skill": tr("Skill / spells")})

    # ------------------------------------------------------------ quit
    def uninstall(self, keep_autostart=False):
        """Remove everything the app put on this PC: the start-with-Windows entry and its data
        folder (settings, names read from the game, downloaded readers, logs), deleted here and now;
        for the exe also the exe itself, which a small hidden PowerShell step deletes once the
        app has exited (a running program can't delete its own file)."""
        import shutil
        import subprocess
        log.info("uninstalling")
        if not keep_autostart:
            self._set_autostart(False)
        self.scanner.stop_event.set()
        self.hotkeys.clear()
        self.tray.hide()
        self.scanner.join(timeout=2)
        for h in list(logging.getLogger().handlers):  # let go of the log file
            h.close()
            logging.getLogger().removeHandler(h)
        # only what the app itself made: the data folder may be one the player chose (--profile)
        for name in ("settings.json", "settings.tmp", "settings.broken.json"):
            try:
                (paths.user_root() / name).unlink()
            except OSError:
                pass
        for name in ("text", "logs", "models", "layout"):
            shutil.rmtree(paths.user_root() / name, ignore_errors=True)
        try:
            paths.user_root().rmdir()  # only if nothing else is in it
        except OSError:
            pass
        if paths.FROZEN:
            pids = [os.getpid(), os.getppid()]  # the one-file exe and its starter
            exe = sys.executable.replace("'", "''")
            script = (f"Wait-Process -Id {','.join(map(str, pids))} -Timeout 30 -ErrorAction SilentlyContinue; "
                      f"Start-Sleep -Milliseconds 500; Remove-Item -LiteralPath '{exe}' -Force "
                      "-ErrorAction SilentlyContinue")
            if keep_autostart:  # (testing) trace the step next to the test profile
                tr_ = str(paths.user_root().parent / f"uninstall_trace_{paths.user_root().name}.txt").replace("'", "''")
                script = (f"'start {pids}' | Out-File -LiteralPath '{tr_}'; " + script +
                          f"; 'exists after: ' + (Test-Path -LiteralPath '{exe}') + ' ' + ($Error -join ' / ') | "
                          f"Out-File -Append -LiteralPath '{tr_}'")
                log.info("uninstall helper: %s", script)
            cmd = ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", script]
            # no window, own process group; not DETACHED_PROCESS: PowerShell quits at once without a console
            flags = 0x08000000 | 0x00000200
            try:  # also outlive a job object the app may run in
                subprocess.Popen(cmd, creationflags=flags | 0x01000000)
            except OSError:
                subprocess.Popen(cmd, creationflags=flags)
        QApplication.exit(0)  # no _save(): the settings are gone

    def restart_updated(self):
        """The new exe is in place: start it and close this one."""
        args = ["--background"] + (["--profile", self.args.profile] if self.args.profile else [])
        args += ["--window", self.args.window] if self.args.window else []
        restart(Path(sys.executable), args)
        self.quit()

    def quit(self):
        log.info("quitting")
        self.scanner.stop_event.set()
        self.hotkeys.clear()
        self._save()
        self.tray.hide()
        self.scanner.join(timeout=2)
        QApplication.exit(0)  # exit(), not quit(): quit() asks the windows and the settings window says no


def set_low_priority():
    try:
        ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x4000)
    except Exception:
        pass
