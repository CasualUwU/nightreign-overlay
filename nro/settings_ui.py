"""Settings window: General, Layout and look, Game data, About."""
import os
import sys
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QKeySequence, QPalette, QPixmap
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog,
                               QFontComboBox, QFormLayout, QFrame, QGraphicsItem, QGridLayout, QGroupBox, QHBoxLayout,
                               QKeySequenceEdit, QLabel, QListWidget, QListWidgetItem, QMessageBox, QProgressBar,
                               QPushButton, QScrollArea, QSlider, QSplitter, QStackedWidget,
                               QStyleFactory, QToolButton, QVBoxLayout, QWidget)

from . import APP_NAME, REPO_URL, __version__, card, extra_models, gamefiles, i18n, paths, settings
from .app import make_icon
from .i18n import tr
from .layout_editor import CardItem, LayoutView, MockScene
from .timer import Phase

GOLD = "#c9a24a"
QSS = f"""
* {{ font-size: 10pt; }}
QWidget {{ background: #15130f; color: #e6dfcf; }}
QLabel#h1 {{ font-size: 17pt; font-weight: 600; color: #f0e6cc; font-family: Georgia; }}
QLabel#sub {{ color: #9a927f; }}
QLabel#muted {{ color: #8d8573; font-size: 9pt; }}
QLabel#warn {{ color: #ffb35c; }}
QLabel#ok {{ color: #8fd46b; }}
QLabel#brand {{ font-family: Georgia; font-size: 13pt; color: #e8c77a; padding: 18px 18px 4px 18px; background: transparent; }}
QLabel#version {{ color: #6f6858; font-size: 8.5pt; padding: 0 18px 14px 18px; background: transparent; }}
QFrame#sidebar {{ background: #0f0d0a; border-right: 1px solid #2a241a; }}
QListWidget#nav {{ background: transparent; border: none; outline: 0; }}
QListWidget#nav::item {{ padding: 10px 16px; border-left: 3px solid transparent; color: #bdb5a2; }}
QListWidget#nav::item:hover {{ background: #1a1712; color: #e6dfcf; }}
QListWidget#nav::item:selected {{ background: #221d15; color: #e8c77a; border-left: 3px solid {GOLD}; }}
QFrame#welcome {{ background: #221d14; border: 1px solid #5c4b2c; border-radius: 8px; }}
QFrame#welcome QLabel {{ background: transparent; }}
QFrame#statuspill {{ background: #1a1712; border: 1px solid #2e281d; border-radius: 12px; }}
QFrame#statuspill QLabel {{ background: transparent; }}
QGroupBox {{ border: 1px solid #2e281d; border-radius: 8px; margin-top: 16px; padding: 14px 12px 10px 12px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; color: {GOLD}; font-weight: 600; }}
QPushButton {{ background: #2a241a; border: 1px solid #4a3f2a; border-radius: 5px; padding: 6px 14px; }}
QPushButton:hover {{ border-color: {GOLD}; background: #322a1d; }}
QPushButton:pressed {{ background: #3a3122; }}
QPushButton:disabled {{ color: #6f6858; border-color: #2e281d; }}
QPushButton#primary {{ background: {GOLD}; color: #15130f; border: none; font-weight: 600; }}
QPushButton#primary:hover {{ background: #dbb45a; }}
QPushButton#swatch {{ padding: 0; border-radius: 4px; min-width: 44px; max-width: 44px; min-height: 22px; max-height: 22px; }}
QComboBox, QSpinBox, QDoubleSpinBox, QLineEdit, QKeySequenceEdit, QFontComboBox {{
    background: #1e1a14; border: 1px solid #3d3424; border-radius: 4px; padding: 4px 8px; min-height: 20px; }}
QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover, QKeySequenceEdit:hover {{ border-color: #6b5a3a; }}
QToolButton#arrow {{ background: #2a241a; border: 1px solid #3d3424; border-radius: 2px; color: #c9b88f;
    font-size: 6pt; padding: 0; }}
QToolButton#arrow:hover {{ background: #3a3122; color: #f0e6cc; }}
QComboBox QAbstractItemView {{ background: #1e1a14; border: 1px solid #3d3424; selection-background-color: #3a3122; }}
QCheckBox {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator {{ width: 16px; height: 16px; border: 1px solid #5a4d33; border-radius: 3px; background: #1e1a14; }}
QCheckBox::indicator:checked {{ background: {GOLD}; border-color: {GOLD}; image: none; }}
QSlider::groove:horizontal {{ height: 4px; background: #3d3424; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {GOLD}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: #e8c77a; width: 14px; margin: -6px 0; border-radius: 7px; }}
QProgressBar {{ background: #1e1a14; border: 1px solid #3d3424; border-radius: 4px; text-align: center; height: 16px; }}
QProgressBar::chunk {{ background: {GOLD}; border-radius: 3px; }}
QScrollArea {{ border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: #3d3424; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QToolTip {{ background: #221d15; color: #e6dfcf; border: 1px solid #5c4b2c; }}
"""


def apply_theme(app):
    app.setStyle(QStyleFactory.create("Fusion"))
    pal = QPalette()
    for role, c in [(QPalette.Window, "#15130f"), (QPalette.WindowText, "#e6dfcf"), (QPalette.Base, "#1e1a14"),
                    (QPalette.AlternateBase, "#221d15"), (QPalette.Text, "#e6dfcf"), (QPalette.Button, "#2a241a"),
                    (QPalette.ButtonText, "#e6dfcf"), (QPalette.Highlight, "#5c4b2c"),
                    (QPalette.HighlightedText, "#ffffff"), (QPalette.ToolTipBase, "#221d15"),
                    (QPalette.ToolTipText, "#e6dfcf"), (QPalette.PlaceholderText, "#6f6858")]:
        pal.setColor(role, QColor(c))
    app.setPalette(pal)
    app.setFont(i18n.font("Segoe UI"))  # with a clear CJK font after it (i18n.CJK_FONTS)
    app.setStyleSheet(QSS)
    app.setWindowIcon(make_icon())


# ---------------------------------------------------------------- small widgets
def label(text, name=None, wrap=True):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    l.setTextInteractionFlags(Qt.TextBrowserInteraction)
    l.setOpenExternalLinks(True)
    return l


def number_field(value, lo, hi, step, unit, on_change):
    """A number box: type just the number (the unit is fixed beside it), or use the arrows
    (also the Up/Down keys)."""
    box = QDoubleSpinBox()
    box.setRange(lo, hi)
    box.setSingleStep(step)
    box.setDecimals(1)
    box.setValue(value)
    box.setButtonSymbols(QAbstractSpinBox.NoButtons)
    box.setFixedWidth(64)
    box.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    box.valueChanged.connect(on_change)
    arrows = QWidget()
    al = QVBoxLayout(arrows)
    al.setContentsMargins(0, 0, 0, 0)
    al.setSpacing(1)
    for text, d in (("\u25b2", 1), ("\u25bc", -1)):
        b = QToolButton()
        b.setObjectName("arrow")
        b.setText(text)
        b.setAutoRepeat(True)
        b.setFixedSize(20, 13)
        b.clicked.connect(lambda _=False, d=d: box.stepBy(d))
        al.addWidget(b)
    w = hrow(box, arrows, QLabel(unit))
    w.box = box
    return w


def hrow(*widgets, stretch=True):
    w = QWidget()
    l = QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(8)
    for x in widgets:
        l.addWidget(x) if isinstance(x, QWidget) else l.addSpacing(x)
    if stretch:
        l.addStretch(1)
    return w


class NoWheel(QObject):
    """Select boxes, number boxes and sliders ignore the mouse wheel (the page scrolls
    instead), so nothing changes by accident while scrolling."""

    def eventFilter(self, obj, e):
        if e.type() == QEvent.Wheel and isinstance(obj, (QComboBox, QAbstractSpinBox, QSlider)):
            e.ignore()
            return True  # ignored: Qt hands the wheel to the parent (the scrolling page)
        return False


def swatch_grid(pairs, cols):
    """Colour swatches, each right next to its own name, in even columns."""
    grid = QGridLayout()
    grid.setHorizontalSpacing(28)
    grid.setVerticalSpacing(8)
    for i, (name, button) in enumerate(pairs):
        cell = QWidget()
        h = QHBoxLayout(cell)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(10)
        h.addWidget(button)
        h.addWidget(QLabel(name))
        h.addStretch(1)
        grid.addWidget(cell, i // cols, i % cols)
    for c in range(cols):
        grid.setColumnStretch(c, 1)
    w = QWidget()
    w.setLayout(grid)
    return w


class ColorButton(QPushButton):
    def __init__(self, color, on_change):
        super().__init__()
        self.setObjectName("swatch")
        self.setCursor(Qt.PointingHandCursor)
        self.on_change = on_change
        self.set(color)
        self.clicked.connect(self._pick)

    def set(self, color):
        self.color = color
        self.setStyleSheet(f"QPushButton#swatch {{ background: {color}; border: 1px solid #5a4d33; }}"
                           f"QPushButton#swatch:hover {{ border: 1px solid #e8c77a; }}")
        self.setToolTip(color)

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.color), self, tr("Choose a colour"))
        if c.isValid():
            self.set(c.name())
            self.on_change(c.name())


class Page(QScrollArea):
    def __init__(self, title, subtitle):
        super().__init__()
        self.setWidgetResizable(True)
        inner = QWidget()
        self.box = QVBoxLayout(inner)
        self.box.setContentsMargins(32, 26, 32, 26)
        self.box.setSpacing(10)
        self.box.addWidget(label(title, "h1"))
        self.box.addWidget(label(subtitle, "sub"))
        self.setWidget(inner)

    def group(self, title):
        g = QGroupBox(title)
        f = QFormLayout(g)
        f.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        f.setHorizontalSpacing(18)
        f.setVerticalSpacing(10)
        f.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.box.addWidget(g)
        return f

    def end(self):
        self.box.addStretch(1)


# ---------------------------------------------------------------- window

class _Downloads(QObject):
    """Downloads one optional reader at a time in a background thread."""
    progress = Signal(str, int, int)
    finished = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.busy, self.cancel = None, False

    def start(self, lang):
        import threading
        self.busy, self.cancel = lang, False

        def run():
            err = ""
            try:
                extra_models.download(lang, lambda d, t: self.progress.emit(lang, d, t), lambda: self.cancel)
            except extra_models.Cancelled:
                pass
            except Exception as e:
                err = str(e)
            self.busy = None
            self.finished.emit(lang, err)
        threading.Thread(target=run, daemon=True, name="model-download").start()

class SettingsWindow(QWidget):
    PAGES = ["general", "look", "game", "about"]
    OLD_PAGES = {"layout": "look", "appearance": "look"}

    def __init__(self, ctrl):
        super().__init__()
        self.ctrl, self.s = ctrl, ctrl.s
        self._no_wheel = NoWheel(self)
        QApplication.instance().installEventFilter(self._no_wheel)
        self.setWindowTitle(f"{APP_NAME} \u2014 " + tr("Settings"))
        self.setWindowIcon(make_icon())
        self.resize(1360, 820)
        self.setMinimumSize(1080, 640)
        self._welcome = False
        self._root = QHBoxLayout(self)
        self._root.setContentsMargins(0, 0, 0, 0)
        self._root.setSpacing(0)
        self._body = None
        self._index = 0
        self.build()
        ctrl.status_changed.connect(self._status)
        ctrl.settings_changed.connect(self._sync)
        ctrl.names_progress.connect(self._names_progress)
        ctrl.names_done.connect(self._names_done)
        ctrl.boxes_found.connect(self._layout_from_settings)
        ctrl.updates.changed.connect(self._refresh_update)
        ctrl.updates.progress.connect(self._update_progress)

    # ---- construction (rebuilt when the language changes)
    def build(self):
        if self._body is not None:
            self._index = self.nav.currentRow()
            self._body.setParent(None)
            self._body.deleteLater()
        self._body = QWidget()
        self._root.addWidget(self._body)
        lay = QHBoxLayout(self._body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        side = QFrame()
        side.setObjectName("sidebar")
        side.setFixedWidth(220)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 12)
        sl.setSpacing(0)
        sl.addWidget(label(APP_NAME, "brand"))
        sl.addWidget(label(tr("Version") + " " + __version__, "version"))
        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        for key, text in zip(self.PAGES, [tr("General"), tr("Layout and look"), tr("Game data"), tr("About")]):
            QListWidgetItem(text, self.nav)
        sl.addWidget(self.nav, 1)
        self.update_btn = QPushButton()  # only there when a newer version is out
        self.update_btn.setObjectName("primary")
        self.update_btn.clicked.connect(lambda: self.go("about"))
        ub = QWidget()
        ul = QVBoxLayout(ub)
        ul.setContentsMargins(12, 0, 12, 10)
        ul.addWidget(self.update_btn)
        sl.addWidget(ub)
        pill = QFrame()
        pill.setObjectName("statuspill")
        pl = QHBoxLayout(pill)
        pl.setContentsMargins(10, 6, 10, 6)
        self.dot = QLabel("\u25cf")
        self.status_lbl = label("", wrap=True)
        self.status_lbl.setObjectName("muted")
        pl.addWidget(self.dot, 0, Qt.AlignTop)
        pl.addWidget(self.status_lbl, 1)
        wrap = QWidget()
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(12, 0, 12, 0)
        wl.addWidget(pill)
        quit_btn = QPushButton(tr("Quit Nightreign Overlay"))
        quit_btn.setToolTip(tr("Close the overlay completely (it otherwise keeps running in the tray)."))
        quit_btn.clicked.connect(self.ctrl.quit)
        wl.addSpacing(8)
        wl.addWidget(quit_btn)
        sl.addWidget(wrap)
        lay.addWidget(side)

        self._toggles = {}
        self.stack = QStackedWidget()
        for build in (self._general, self._look, self._game, self._about):
            self.stack.addWidget(build())
        lay.addWidget(self.stack, 1)
        self.nav.currentRowChanged.connect(self._page_changed)
        self.nav.setCurrentRow(self._index)
        self._status(self.ctrl.status)
        self._refresh_update()

    def go(self, page):
        page, _, screen = page.partition(":")  # "look:map" also picks the editor's screen
        screen = screen.split(":")[0]
        page = self.OLD_PAGES.get(page, page)
        if screen and page == "look":
            self._set_screen(screen)
        if page in self.PAGES:
            self.nav.setCurrentRow(self.PAGES.index(page))

    def show_welcome(self):
        self._welcome = True
        self.welcome.setVisible(True)

    def _page_changed(self, i):
        self.stack.setCurrentIndex(i)

    def _status(self, text):
        self.status_lbl.setText(text)
        watching = text == tr("Watching")
        waiting = text == tr("Waiting for the game")
        self.dot.setStyleSheet(f"color: {'#8fd46b' if watching else '#e8c77a' if not waiting else '#6f6858'};"
                               "background: transparent;")

    def changed(self):
        self.ctrl.changed()

    # ---- General
    def _general(self):
        s = self.s
        pg = Page(tr("General"), tr("Most people never need to change anything here."))
        self.welcome = QFrame()
        self.welcome.setObjectName("welcome")
        wl = QVBoxLayout(self.welcome)
        wl.setContentsMargins(16, 12, 16, 12)
        wl.addWidget(label("<b style='color:#e8c77a'>" + tr("Welcome!") + "</b>"))
        wl.addWidget(label(tr(
            "Setup is automatic: the app finds the game and reads weapon names and stats from it. "
            "1) Pick the language you want the cards in below. 2) Play: open the equipment menu on a "
            "weapon to see its card; on character selection or the map a Nightlord card appears. "
            "The app keeps running in the system tray when you close this window.")))
        self.welcome.setVisible(self._welcome)
        pg.box.addWidget(self.welcome)

        f = pg.group(tr("Language"))
        lang = QComboBox()
        win = i18n.windows_language() or "en"
        lang.addItem(tr("Same as Windows ({name})").format(name=i18n.native(win)), "auto")
        for code in ("en", "zh-TW", "zh-CN", "ja"):
            nat, eng = i18n.LANGUAGES[code][:2]
            lang.addItem(nat if nat == eng else f"{nat}  \u2014  {eng}", code)
        lang.setCurrentIndex(max(0, lang.findData(s.get("language", "auto"))))
        lang.currentIndexChanged.connect(lambda: self._set_language(lang.currentData()))
        f.addRow(tr("Cards and this window in"), lang)
        f.addRow(label(tr("This only changes what the app shows. The game can be in any language: "
                              "names are recognised in all of them automatically."), "muted"))

        f = pg.group(tr("Overlay"))
        en = QCheckBox(tr("Show the overlay"))
        en.setChecked(s.get("overlay_enabled", True))
        en.toggled.connect(lambda v: (s.update(overlay_enabled=v), self.changed()))
        self.enabled_cb = en
        f.addRow(en)
        for key, text in (("weapon", tr("Show the equipment card (weapons and items)")),
                          ("nightlord", tr("Show the Nightlord card (character selection and map)")),
                          ("boss_bars", tr("Show boss negations and resistances under boss health bars")),
                          ("timer", tr("Show the circle timer"))):
            f.addRow(self._card_toggle(key, text))
        rs = self.save_cb = QCheckBox(tr("Also read the in-game clock from my save file (more reliable)"))
        rs.setChecked(s["timer"].get("read_save", True))
        rs.setToolTip(tr("Read only: the save is never changed. Without it the timer needs to see the "
                         "\"DAY\" banner or the game's rain message."))
        rs.setEnabled(s["show"].get("timer", True))
        rs.toggled.connect(lambda v: (s["timer"].__setitem__("read_save", v), self.changed()))
        f.addRow(rs)
        hk = QKeySequenceEdit(QKeySequence(s.get("hotkey_toggle", "")))
        hk.setMaximumSequenceLength(1)
        clear = QPushButton(tr("Clear"))
        self.hotkey_warn = label("", "warn")
        self.hotkey_warn.setVisible(not getattr(self.ctrl, "hotkey_ok", True))
        self.hotkey_warn.setText(tr("That key combination is used by another program."))

        def set_hk(seq):
            s["hotkey_toggle"] = seq.toString(QKeySequence.PortableText)
            self.changed()
            self.hotkey_warn.setVisible(not self.ctrl.hotkey_ok)
        hk.editingFinished.connect(lambda: set_hk(hk.keySequence()))
        clear.clicked.connect(lambda: (hk.clear(), set_hk(QKeySequence())))
        f.addRow(tr("Show/hide hotkey"), hrow(hk, clear))
        f.addRow("", self.hotkey_warn)
        sw = QCheckBox(tr("Start with Windows (in the tray)"))
        sw.setChecked(s.get("start_with_windows", False))
        sw.toggled.connect(lambda v: (s.update(start_with_windows=v), self.changed()))
        f.addRow(sw)
        pg.end()
        return pg

    def _set_language(self, code):
        self.s["language"] = code
        self.changed()
        QTimer.singleShot(0, self._rebuild)

    def _rebuild(self):
        self.setWindowTitle(f"{APP_NAME} \u2014 " + tr("Settings"))
        self.build()

    # ---- Layout
    SCREENS = (("menu", "Equipment"), ("map", "Nightlord"), ("fight", "Boss"), ("timer", "Circle timer"))

    CARDS = {"menu": "weapon", "map": "nightlord", "fight": "boss_bars", "timer": "timer"}  # screen -> its card

    def _card_toggle(self, key, text):
        """A checkbox for one card. Each card has one on the General page and one in the layout
        editor: they change together."""
        cb = QCheckBox(text)
        cb.setChecked(self.s["show"].get(key, True))
        self._toggles.setdefault(key, []).append(cb)

        def toggled(on):
            self.s["show"][key] = on
            for other in self._toggles[key]:
                other.blockSignals(True)
                other.setChecked(on)
                other.blockSignals(False)
            if key == "timer":
                self.save_cb.setEnabled(on)
            self._fade_cards()
            self.changed()
        cb.toggled.connect(toggled)
        return cb

    def _fade_cards(self):
        """A card that is switched off shows faintly in the editor."""
        for key, it in (("weapon", self.card_item), ("nightlord", self.nl_item), ("boss_bars", self.bar_item),
                        ("timer", self.timer_item)):
            it.setOpacity(1.0 if self.s["show"].get(key, True) else 0.3)

    def _look(self):
        """Layout and look on one page: the screens with their cards on the left (each change shows
        there at once), the card's look on the right."""
        split = QSplitter(Qt.Horizontal)
        split.setChildrenCollapsible(False)
        split.addWidget(self._layout())
        self._look_right = QWidget()
        rl = QVBoxLayout(self._look_right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(self._appearance())
        self._look_right.setMinimumWidth(470)
        split.addWidget(self._look_right)
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        split.setSizes([660, 480])
        return split

    def _layout(self):
        s = self.s
        pg = QWidget()
        v = QVBoxLayout(pg)
        v.setContentsMargins(28, 26, 16, 20)
        v.setSpacing(10)
        v.addWidget(label(tr("Layout and look"), "h1"))
        v.addWidget(label(tr("Pick a screen and drag its card where you want it; drag a corner square to resize. "
                             "The look settings on the right show here at once. \"Edit in full screen\" shows "
                             "the screen at its real size."), "sub"))

        bar = QHBoxLayout()
        bar.addWidget(QLabel(tr("Screen")))
        self.screen_box = QComboBox()
        for key, text in self.SCREENS:
            self.screen_box.addItem(tr(text), key)
        self.screen_box.currentIndexChanged.connect(lambda _: self._set_screen(self.screen_box.currentData()))
        bar.addWidget(self.screen_box)
        bar.addStretch(1)
        full = QPushButton(tr("Edit in full screen"))
        full.setObjectName("primary")
        full.clicked.connect(self._edit_full)
        bar.addWidget(full)
        v.addLayout(bar)

        scene = self.scene = MockScene()
        for key, _ in self.SCREENS:
            scene.set_picture(key, self._picture(key))
        self.view = LayoutView(scene)
        self.card_item = CardItem(self._sample(), s["style"], s["show"], s["card"]["x"], s["card"]["y"],
                                  s["card"].get("scale", 1.0), tr("Weapon card"))
        self.card_item.changed.connect(self._card_edited)
        scene.addItem(self.card_item)
        lang = self.ctrl.display_language()
        # one Nightlord card: shown at this spot on the map and on character selection alike
        self.nl_item = CardItem(card.sample_boss(self.ctrl.gd, lang), s["style"], s["show"], 0, 0,
                                s["boss_card"].get("scale", 1.0), tr("Nightlord card"), "#ff8a5c")
        self.nl_item.changed.connect(self._nl_edited)
        scene.addItem(self.nl_item)
        self.nl_items = {"map": self.nl_item}
        self.bar_item = CardItem(self._bar_sample(), s["style"], s["show"], 0, 0,
                                 s["bar_line"].get("scale", 0.85), tr("Boss line"), "#ff6a50")
        self.bar_item.changed.connect(self._bar_edited)
        # the boss line has only two places, on top of or under the bar: it can't be dragged, only resized
        self.bar_item.setFlag(QGraphicsItem.ItemIsMovable, False)
        scene.addItem(self.bar_item)
        self.timer_item = CardItem(self._timer_sample(), s["style"], s["show"], 0, 0,
                                   s["timer"].get("scale", 1.0), tr("Circle timer"), "#7fb2ff")
        self.timer_item.changed.connect(self._timer_edited)
        scene.addItem(self.timer_item)
        self._mock_texts()
        v.addWidget(self.view, 1)

        # one row for every screen, so the picture keeps its size and place
        bottom = QHBoxLayout()
        self.card_toggles = {mode: self._card_toggle(key, tr("Show this card in the game"))
                             for mode, key in self.CARDS.items()}
        for cb in self.card_toggles.values():
            bottom.addWidget(cb)
        self.bar_place = self._bar_place_box()
        self.bar_place.setToolTip(tr("Always lined up with the bar's right end. Drag a corner to resize."))
        bottom.addSpacing(12)
        bottom.addWidget(self.bar_place)
        bottom.addStretch(1)
        reset = QPushButton(tr("Reset layout"))
        reset.clicked.connect(self._reset_layout)
        bottom.addWidget(reset)
        v.addLayout(bottom)
        self._layout_from_settings()
        self._fade_cards()
        self._set_screen("menu")
        return pg

    def _bar_place_box(self):
        box = QComboBox()
        box.addItem(tr("Under the health bar"), "below")
        box.addItem(tr("Above the health bar"), "above")
        box.setCurrentIndex(max(0, box.findData(self.s["bar_line"].get("place", "below"))))
        box.currentIndexChanged.connect(lambda _: self._bar_place_changed(box.currentData()))
        return box

    def _edit_full(self):
        from .layout_editor import FullScreenEditor
        win = self.window()
        ed = self._full = FullScreenEditor(self.scene, [(k, tr(t)) for k, t in self.SCREENS],
                                           self.screen_box.currentData(), self._set_screen,
                                           self._bar_place_box(), win.screen())

        def back():
            self._full = None
            win.show()
            win.raise_()
            win.activateWindow()
            self.view.fitInView(self.view.sceneRect(), Qt.KeepAspectRatio)
        ed.setStyleSheet(win.styleSheet())
        ed.done.connect(back)
        win.hide()
        ed.start()

    def _bar_sample(self):
        gd, lang = self.ctrl.gd, self.ctrl.display_language()
        st = gd.npc_stats(903251600) or {"neg": {k: 0 for k in ("standard", "slash", "strike", "pierce", "magic",
                                                                  "fire", "lightning", "holy")}, "res": {}}
        return card.build_bar_model(st, lang, "sample")

    def _timer_sample(self):
        return card.build_timer_model(Phase("first_in", 192, 1), self.ctrl.display_language())

    def _timer_edited(self):
        r = self.timer_item.scene_rect()
        self.s["timer"].update(right=r.right() / 1920, bottom=r.bottom() / 1080, scale=round(self.timer_item.card_scale, 3))
        self.changed()

    def _set_screen(self, mode):
        self.scene.set_mode(mode)
        self.timer_item.setVisible(mode == "timer")
        self.card_item.setVisible(mode == "menu")
        self.nl_item.setVisible(mode == "map")
        self.bar_item.setVisible(mode == "fight")
        self.bar_place.setVisible(mode == "fight")
        for m, cb in self.card_toggles.items():
            cb.setVisible(m == mode)
        if self.screen_box.currentData() != mode:
            self.screen_box.setCurrentIndex(self.screen_box.findData(mode))
        if getattr(self, "_full", None):
            self._full.show_mode(mode)

    def _sample(self):
        return card.sample_model(self.ctrl.gd, self.ctrl.display_language(), self.s["show"], self.s["style"])

    def _mock_texts(self):
        # the mock shows names in the game's language (what the player sees in game)
        gl = self.ctrl.game_language() or self.ctrl.display_language()
        gd = self.ctrl.gd
        w = next((x for x in gd.weapons if x["name"] == "Blade of Calling"), None)
        if w:
            self.scene.set_texts(gd.weapon_name(w, gl), gd.skill_name(w["skill"], gl) or "")
        self.scene.boss_text = gd.npc_name(903251600, gl)

    def _card_edited(self):
        x, y = self.card_item.pos_frac()
        self.s["card"].update(x=x, y=y, scale=round(self.card_item.card_scale, 3))
        self.changed()

    def _nl_edited(self):
        r = self.nl_item.scene_rect()
        bc = self.s["boss_card"]
        spot = {"cx": r.center().x() / 1920, "y": r.top() / 1080}
        bc["map"], bc["select"] = spot, dict(spot)  # character selection uses the same spot
        bc["scale"] = round(self.nl_item.card_scale, 3)
        self.changed()

    @staticmethod
    def _picture(mode):
        """The game screen shipped with the app, behind a screen in the editor."""
        f = paths.RES / "layout" / f"{'fight' if mode == 'timer' else mode}.jpg"
        pm = QPixmap(str(f)) if f.exists() else None
        return pm if pm is not None and not pm.isNull() else None

    def _bar_edited(self):
        bl = self.s["bar_line"]
        bl.pop("dx", None)
        bl.pop("dy", None)
        bl["scale"] = round(self.bar_item.card_scale, 3)
        self._place_bar_item()  # its place is fixed: under or above the bar, at its right end
        self.changed()

    def _bar_place_changed(self, place):
        self.s["bar_line"]["place"] = place
        for box in (self.bar_place, getattr(getattr(self, "_full", None), "bar_place", None)):
            if box is not None and box.currentData() != place:
                box.blockSignals(True)
                box.setCurrentIndex(box.findData(place))
                box.blockSignals(False)
        self._place_bar_item()
        self.changed()

    def _place_bar_item(self):
        bl, b = self.s["bar_line"], MockScene.BAR
        it = self.bar_item
        it.blockSignals(True)
        it.set_look(scale=bl.get("scale", 0.85))
        r = it.scene_rect()
        y = b.top() - 3 - r.height() if bl.get("place") == "above" else b.bottom() + 2
        it.setPos(b.right() - r.width(), y)
        it.blockSignals(False)

    def _reset_layout(self):
        settings.reset_layout(self.s)
        self._layout_from_settings()
        self.changed()

    def _layout_from_settings(self):
        s = self.s
        c = s["card"]
        self.card_item.blockSignals(True)
        self.card_item.setPos(c["x"] * 1920, c["y"] * 1080)
        self.card_item.set_look(scale=c.get("scale", 1.0))
        self.card_item.blockSignals(False)
        bc, it = s["boss_card"], self.nl_item
        it.blockSignals(True)
        it.set_look(scale=bc.get("scale", 1.0))
        w = it.scene_rect().width()
        it.setPos(bc["map"]["cx"] * 1920 - w / 2, bc["map"]["y"] * 1080)
        it.blockSignals(False)
        t, it = s["timer"], self.timer_item
        it.blockSignals(True)
        it.set_look(scale=t.get("scale", 1.0))
        r = it.scene_rect()
        it.setPos(t["right"] * 1920 - r.width(), t["bottom"] * 1080 - r.height())
        it.blockSignals(False)
        self.bar_place.blockSignals(True)
        self.bar_place.setCurrentIndex(max(0, self.bar_place.findData(s["bar_line"].get("place", "below"))))
        self.bar_place.blockSignals(False)
        self._place_bar_item()

    # ---- Appearance
    def _appearance(self):
        s = self.s
        st = s["style"]
        pg = Page(tr("Look"), tr("How the cards look. Changes show on the left and in the game right away."))
        pg.box.setContentsMargins(12, 26, 18, 26)
        pg.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        f = pg.group(tr("Theme"))
        theme = QComboBox()
        for name in settings.THEMES:
            theme.addItem(tr(name), name)
        theme.addItem(tr("Custom"), "Custom")
        theme.setCurrentIndex(max(0, theme.findData(s.get("theme", "Nightreign"))))
        self.theme_box = theme

        def use_theme():
            name = theme.currentData()
            if name in settings.THEMES:
                settings.apply_theme(s, name)
                self._style_changed(rebuild=True)
        theme.currentIndexChanged.connect(use_theme)
        f.addRow(tr("Preset"), theme)

        def edit(key, val):
            st[key] = val
            s["theme"] = "Custom"
            self.theme_box.blockSignals(True)
            self.theme_box.setCurrentIndex(self.theme_box.findData("Custom"))
            self.theme_box.blockSignals(False)
            self._style_changed()

        f = pg.group(tr("Colours"))
        items = [("title_color", tr("Titles")), ("text_color", tr("Text")), ("muted_color", tr("Labels")),
                 ("skill_color", tr("Headings")), ("bg_color", tr("Background")), ("border_color", tr("Border"))]
        f.addRow(swatch_grid([(name, ColorButton(st.get(k, "#ffffff"), lambda c, k=k: edit(k, c)))
                              for k, name in items], 2))
        op = QSlider(Qt.Horizontal)
        op.setRange(0, 100)
        op.setValue(round(st.get("bg_opacity", 0.86) * 100))
        opv = QLabel(f"{op.value()}%")
        op.valueChanged.connect(lambda v: (opv.setText(f"{v}%"), edit("bg_opacity", v / 100)))
        f.addRow(tr("Background opacity"), hrow(op, opv, stretch=False))
        sh = QCheckBox(tr("Text shadow"))
        sh.setToolTip(tr("Text shadow (helps readability with a see-through background)"))
        sh.setChecked(bool(st.get("text_shadow")))
        sh.toggled.connect(lambda v: edit("text_shadow", v))
        f.addRow(sh)

        f = pg.group(tr("Damage type and scaling colours"))
        L = i18n.labels(self.ctrl.display_language())
        pairs = [(L["elements"][i], ColorButton(st["element_colors"].get(e, "#ffffff"),
                                                lambda c, e=e: (st["element_colors"].__setitem__(e, c), edit("_", 0))))
                 for i, e in enumerate(i18n.ELEMENTS)]
        pairs.append((tr("Status"), ColorButton(st.get("status_color", "#d8a0e8"), lambda c: edit("status_color", c))))
        pairs += [(tr("Scaling") + " " + letter,
                   ColorButton(st["letter_colors"].get(letter, "#ffffff"),
                               lambda col, l=letter: (st["letter_colors"].__setitem__(l, col), edit("_", 0))))
                  for letter in "SABCDE"]
        f.addRow(swatch_grid(pairs, 3))

        f = pg.group(tr("Text and shape"))
        tf = QFontComboBox()
        tf.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        tf.setMinimumContentsLength(14)
        tf.setCurrentFont(QFont(st.get("title_font", "Georgia")))
        tf.currentFontChanged.connect(lambda font: edit("title_font", font.family()))
        f.addRow(tr("Name font"), tf)
        bf = QFontComboBox()
        bf.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        bf.setMinimumContentsLength(14)
        bf.setCurrentFont(QFont(st.get("font", "Segoe UI")))
        bf.currentFontChanged.connect(lambda font: edit("font", font.family()))
        f.addRow(tr("Text font"), bf)

        def dspin(key, lo, hi, step, unit):
            return number_field(float(st.get(key, lo)), lo, hi, step, unit, lambda v: edit(key, v))
        # no text size here: each card's size is set by dragging its corner in the editor
        f.addRow(tr("Corner radius"), dspin("radius", 0, 24, 1, "px"))
        f.addRow(tr("Padding"), dspin("padding", 0, 30, 1, "px"))
        f.addRow(tr("Border width"), dspin("border_width", 0, 6, 0.5, "px"))

        f = pg.group(tr("Show on the card"))
        sc = QComboBox()
        for key, text in (("letter", tr("Letter (S, A, B...)")), ("value", tr("Value (e.g. 73)")),
                          ("both", tr("Letter and value"))):
            sc.addItem(text, key)
        sc.setCurrentIndex(max(0, sc.findData(s["show"].get("scaling_mode", "letter"))))
        sc.currentIndexChanged.connect(lambda: (s["show"].__setitem__("scaling_mode", sc.currentData()),
                                                self._style_changed()))
        f.addRow(tr("Stat scaling"), sc)
        if not card.damage_icons():
            f.addRow(label(tr("Icons appear once names and icons are read from the game (Game data page)."),
                               "muted"))
        for k, name in [("scaling", tr("Stat scaling")), ("bar", tr("Damage split bar")),
                        ("split_text", tr("Damage split (%)")), ("status", tr("Status build-up")),
                        ("types", tr("Physical damage type")), ("crit", tr("Critical")),
                        ("skill", tr("Skill / spell damage split")), ("guard", tr("Guard negation and boost")),
                        ("item_levels", tr("Items: Scholar's levels 2 and 3")),
                        ("title", tr("Weapon name")), ("skill_names", tr("Skill / spell names instead of labels"))]:
            cb = QCheckBox(name)
            cb.setChecked(s["show"].get(k, k not in ("title", "skill_names")))
            cb.toggled.connect(lambda v, k=k: (s["show"].__setitem__(k, v), self._style_changed()))
            f.addRow(cb)
        pg.end()
        return pg

    def _style_changed(self, rebuild=False):
        self.s["style"].pop("_", None)
        self.card_item.set_look(model=self._sample(), style=self.s["style"], show=self.s["show"])
        for it in (*self.nl_items.values(), self.bar_item, self.timer_item):
            it.set_look(style=self.s["style"], show=self.s["show"])
        self._layout_from_settings()  # a card that grows keeps its anchor (boss line: the bar's right end)
        self.changed()
        if rebuild:  # theme preset: refresh all colour buttons
            QTimer.singleShot(0, self._rebuild_look)

    def _rebuild_look(self):
        """A theme preset changes every colour: rebuild the look panel (the editor stays)."""
        lay = self._look_right.layout()
        old = lay.takeAt(0).widget()
        lay.addWidget(self._appearance())
        old.deleteLater()

    # ---- Game data
    def _game(self):
        pg = Page(tr("Game data"), tr("Names (every language) and all numbers on the cards are read from your "
                                      "own copy of the game, so they always match your game version. "
                                      "Read-only: nothing in the game is changed."))
        f = pg.group(tr("Game folder"))
        self.dir_lbl = label("", wrap=True)
        browse = QPushButton(tr("Browse..."))
        browse.clicked.connect(self._browse)
        auto = QPushButton(tr("Find automatically"))
        auto.clicked.connect(self._auto_dir)
        f.addRow(self.dir_lbl)
        f.addRow(hrow(browse, auto))
        f = pg.group(tr("Names and stats"))
        self.names_lbl = label("")
        self.names_btn = QPushButton(tr("Read again"))
        self.names_btn.setObjectName("primary")
        self.names_btn.clicked.connect(self.ctrl.read_names)
        self.names_bar = QProgressBar()
        self.names_bar.setVisible(False)
        self.names_msg = label("", "muted")
        f.addRow(self.names_lbl)
        f.addRow(hrow(self.names_btn))
        f.addRow(self.names_bar)
        f.addRow(self.names_msg)
        f.addRow(label(tr("This happens automatically the first time and after every game update."), "muted"))

        f = pg.group(tr("Text readers for more languages"))
        f.addRow(label(tr("The built-in reader is made for Chinese, Japanese and Latin-script languages, and "
                          "is used for every language. For a game in Korean, Russian, Thai or Arabic, a reader "
                          "made for that language usually reads names better. It is optional: about 10 MB "
                          "each, downloaded from {src} only when you click Download, and checked before "
                          "use. Delete it to go back to the built-in reader.").format(src=extra_models.SOURCE),
                       "muted"))
        self._dl = _Downloads(self)
        self._dl.progress.connect(self._model_progress)
        self._dl.finished.connect(self._model_done)
        self.model_rows = {}
        for lang in extra_models.MODELS:
            name = QLabel(i18n.native(lang))
            name.setMinimumWidth(90)
            name.setLayoutDirection(Qt.LeftToRight)
            name.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            state = label("", "muted", wrap=False)
            btn = QPushButton()
            btn.clicked.connect(lambda _=False, l=lang: self._model_clicked(l))
            bar = QProgressBar()
            bar.setFixedWidth(160)
            bar.setVisible(False)
            self.model_rows[lang] = (state, btn, bar)
            f.addRow(hrow(name, state, bar, btn))
        self._refresh_models()
        pg.end()
        self._refresh_game()
        return pg

    def _refresh_models(self):
        gl = self.ctrl.game_language()
        for lang, (state, btn, bar) in self.model_rows.items():
            busy = self._dl.busy == lang
            if busy:
                state.setText(tr("Downloading..."))
                btn.setText(tr("Cancel"))
            elif extra_models.installed(lang):
                mb = extra_models.size_mb(lang)
                state.setText((tr("Downloaded ({mb:.1f} MB), in use") if lang == gl
                               else tr("Downloaded ({mb:.1f} MB)")).format(mb=mb))
                btn.setText(tr("Delete"))
            else:
                state.setText(tr("Built-in reader"))
                btn.setText(tr("Download"))
            btn.setEnabled(busy or not self._dl.busy)
            bar.setVisible(busy)

    def _model_clicked(self, lang):
        if self._dl.busy == lang:
            self._dl.cancel = True
        elif extra_models.installed(lang):
            try:
                extra_models.delete(lang)
            except OSError as e:
                QMessageBox.warning(self, APP_NAME, tr("Couldn't delete it: {err}").format(err=e))
        elif not self._dl.busy:
            self._dl.start(lang)
        self._refresh_models()

    def _model_progress(self, lang, done, total):
        bar = self.model_rows[lang][2]
        if total:
            bar.setRange(0, total)
            bar.setValue(done)
        else:
            bar.setRange(0, 0)  # size unknown: moving bar

    def _model_done(self, lang, err):
        if err:
            QMessageBox.warning(self, APP_NAME, tr("The download didn't finish: {err}").format(err=err))
        self._refresh_models()

    def _refresh_game(self):
        d = self.ctrl.game_dir
        if d:
            gl = self.ctrl.game_language()
            self.dir_lbl.setText(f"<b>{d}</b><br><span style='color:#8d8573'>" +
                                 tr("Steam runs the game in: {lang}").format(
                                     lang=i18n.native(gl) if gl else tr("unknown")) + "</span>")
        else:
            self.dir_lbl.setText("<span style='color:#ffb35c'>" + tr(
                "The game wasn't found. Click Browse and choose the game's \"Game\" folder "
                "(the one with nightreign.exe).") + "</span>")
        langs = [l for l in self.ctrl.gd.available_languages() if self.ctrl.gd.has_names(l)]
        ok = d and gamefiles.names_are_current(d)
        if langs and len(langs) > 1:
            txt = tr("{w} weapons, {b} Nightlords; names in {n} languages.").format(
                w=len(self.ctrl.gd.weapons), b=len(self.ctrl.gd.bosses), n=len(langs))
            self.names_lbl.setText(("<span style='color:#8fd46b'>\u2713 </span>" if ok else
                                    "<span style='color:#ffb35c'>" + tr("Game updated since; read again.") +
                                    "</span> ") + txt)
        else:
            self.names_lbl.setText("<span style='color:#ffb35c'>" + tr("Names not read yet.") + "</span>")
        self.names_btn.setEnabled(bool(d))

    def _browse(self):
        d = QFileDialog.getExistingDirectory(self, tr("Choose the game's Game folder"),
                                             self.ctrl.game_dir or "C:/Program Files (x86)/Steam/steamapps/common")
        if d:
            p = Path(d)
            for cand in (p, p / "Game"):
                if self.ctrl.set_game_dir(str(cand)):
                    break
            else:
                self.names_msg.setText(tr("That folder doesn't contain the game's data files."))
        self._refresh_game()

    def _auto_dir(self):
        g = gamefiles.find_game_dir()
        if g:
            self.ctrl.set_game_dir(str(g))
        else:
            self.names_msg.setText(tr("Not found in any Steam library. Use Browse."))
        self._refresh_game()

    def _names_progress(self, pct, msg):
        self.names_bar.setVisible(True)
        self.names_bar.setValue(pct)
        self.names_msg.setText(tr(msg) if ":" not in msg else msg)
        self.names_btn.setEnabled(False)

    def _names_done(self, ok, msg):
        card.reload_icons()
        self.names_bar.setVisible(False)
        self.names_msg.setText(msg)
        self._refresh_game()
        self._mock_texts()
        self.card_item.set_look(model=self._sample())
        for it in self.nl_items.values():
            it.set_look(model=card.sample_boss(self.ctrl.gd, self.ctrl.display_language()))
        self.bar_item.set_look(model=self._bar_sample())
        self.timer_item.set_look(model=self._timer_sample())
        self._place_bar_item()

    # ---- About
    def _about(self):
        pg = Page(APP_NAME, tr("Version") + " " + __version__)
        f = pg.group(tr("Updates"))
        cb = QCheckBox(tr("Look for a new version when the game starts, and once a day"))
        cb.setChecked(self.s.get("check_updates", True))
        cb.toggled.connect(lambda v: (self.s.__setitem__("check_updates", v), self.changed()))
        f.addRow(cb)
        f.addRow(label(tr("It asks GitHub for the latest version number. A new version is offered in a small "
                          "window when the game starts, and shows as a green dot on the tray icon. Nothing is "
                          "downloaded until you click Update."), "muted"))
        self.up_state = label("", wrap=True)
        self.up_bar = QProgressBar()
        self.up_bar.setFixedWidth(200)
        self.up_check = QPushButton(tr("Check now"))
        self.up_check.clicked.connect(self.ctrl.updates.check)
        self.up_go = QPushButton(tr("Update"))
        self.up_go.setObjectName("primary")
        self.up_go.clicked.connect(self._update_clicked)
        self.up_page = QPushButton(tr("What's new"))
        self.up_page.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL + "/releases/latest")))
        f.addRow(self.up_state)
        f.addRow(hrow(self.up_go, self.up_check, self.up_page, self.up_bar))
        f = pg.group(tr("About"))
        f.addRow(label(tr("An unofficial, free and open-source fan tool for ELDEN RING NIGHTREIGN. It looks "
                          "at the screen and reads your installed game files; it does not read or change the "
                          "game's memory and does not touch online play. Not affiliated with or endorsed by "
                          "FromSoftware or Bandai Namco.")))
        f.addRow(label(tr("Accuracy: the numbers come from the game's own data tables, but how the game combines them isn't always known, so some values may be off or incomplete, and the screen reader can mistake one name for another. Use the cards as a guide, not as exact truth."), "muted"))
        f.addRow(label(tr("Modded games: the overlay is made and tested for the unmodded game. With mods it may or may not work: mods that change game data can make the numbers wrong, and mods that change the menus, fonts or text can stop the screen reading."), "muted"))
        f = pg.group(tr("Credits"))
        f.addRow(label(
            tr("Game file formats") + ": Smithbox paramdefs and row names (MIT)<br>" +
            tr("Text recognition") + ": RapidOCR, PaddleOCR models, ONNX Runtime (Apache-2.0 / MIT)<br>" +
            tr("Interface") + ": Qt for Python / PySide6 (LGPL-3.0)<br>" +
            tr("All names and numbers are read from your own installed copy of the game.")))
        f = pg.group(tr("Files"))
        b1 = QPushButton(tr("Open settings folder"))
        b1.clicked.connect(lambda: os.startfile(str(paths.user_dir())))
        b2 = QPushButton(tr("Open log folder"))
        b2.clicked.connect(lambda: os.startfile(str(paths.log_dir())))
        b3 = QPushButton(tr("Project page"))
        b3.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(REPO_URL)))
        f.addRow(hrow(b1, b2, b3))
        f = pg.group(tr("Uninstall"))
        f.addRow(label(tr("Removes everything this app put on your PC: the start-with-Windows entry, its "
                          "folder with settings, game data, downloaded readers and logs, and the app file "
                          "itself. Your game is not touched."), "muted"))
        ub = QPushButton(tr("Uninstall Nightreign Overlay..."))
        ub.clicked.connect(self._uninstall)
        f.addRow(hrow(ub))
        pg.end()
        return pg

    def _update_clicked(self):
        up = self.ctrl.updates
        if up.state == "downloading":
            up.cancel()
        elif up.can_install:
            up.install()
        else:  # running from source, or a release without the exe
            QDesktopServices.openUrl(QUrl(REPO_URL + "/releases/latest"))

    def _refresh_update(self):
        up = self.ctrl.updates
        rel, busy = up.available, up.state == "downloading"
        self.update_btn.parentWidget().setVisible(bool(rel))
        if rel:
            self.update_btn.setText(tr("Update to {version}...").format(version=rel.version))
        text = {"checking": tr("Checking..."), "none": tr("You have the latest version."),
                "failed": tr("Couldn't reach GitHub. It will try again later."),
                "downloading": tr("Downloading... The overlay restarts by itself when it's done.")}.get(up.state, "")
        if rel and not busy:
            text = tr("Version {version} is out ({size} MB). Your settings are kept.").format(
                version=rel.version, size=round(rel.size / 2 ** 20)) if rel.size else tr(
                "Version {version} is out.").format(version=rel.version)
            if up.error:
                text += "<br>" + tr("The update didn't work, nothing was changed: {err}").format(err=up.error)
        self.up_state.setText(text)
        self.up_state.setVisible(bool(text))
        self.up_go.setVisible(bool(rel))
        self.up_go.setText(tr("Cancel") if busy else tr("Update"))
        self.up_page.setVisible(bool(rel) and not busy)
        self.up_check.setVisible(not rel)
        self.up_check.setEnabled(up.state != "checking")
        self.up_bar.setVisible(busy)

    def _update_progress(self, done, total):
        self.up_bar.setRange(0, total)
        self.up_bar.setValue(done)

    def _uninstall(self):
        exe = sys.executable if paths.FROZEN else tr("(running from source: the program files are kept)")
        first = QMessageBox.question(
            self, APP_NAME,
            tr("Uninstall Nightreign Overlay?\n\nThis removes:\n\u2022 the start-with-Windows entry\n"
               "\u2022 {data}\n\u2022 {exe}").format(data=paths.user_root(), exe=exe),
            QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Cancel)
        if first != QMessageBox.Yes:
            return
        box = QMessageBox(QMessageBox.Warning, APP_NAME,
                          tr("Are you sure? Your settings and layout can't be brought back."), parent=self)
        go = box.addButton(tr("Uninstall"), QMessageBox.DestructiveRole)
        box.addButton(tr("Keep it"), QMessageBox.RejectRole)
        box.setDefaultButton(box.buttons()[-1])
        box.exec()
        if box.clickedButton() is go:
            self.ctrl.uninstall()

    # ---- external changes
    def _sync(self):
        self.enabled_cb.blockSignals(True)
        self.enabled_cb.setChecked(self.s.get("overlay_enabled", True))
        self.enabled_cb.blockSignals(False)

    def closeEvent(self, e):
        self.ctrl.set_show_boxes(False)
        self.welcome.setVisible(False)
        self._welcome = False
        e.ignore()
        self.hide()
