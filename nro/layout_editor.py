"""Layout editor: a mock 1920x1080 equipment screen with draggable, resizable boxes."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import (QComboBox, QFrame, QGraphicsItem, QGraphicsObject, QGraphicsScene, QGraphicsView,
                               QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

from .card import CardRenderer
from .i18n import tr

W, H = 1920.0, 1080.0
EDGE = 14.0   # grab distance for resizing, in scene pixels
HANDLE = 9.0


class MockScene(QGraphicsScene):
    """The in-game equipment menu at 1920x1080, drawn from positions measured in the game."""

    MODES = ("menu", "map", "fight", "timer")
    # a boss health bar (1080p): the line under it is placed from the bar's bottom-right end
    BAR = QRectF(461, 858, 999, 7)  # the real bar at 1080p: thin, centred, no frame

    def __init__(self):
        super().__init__(0, 0, W, H)
        self.weapon_text = "Alabaster Lord's Sword"
        self.skill_text = "Alabaster Lords' Pull"
        self.spell2_text = ""
        self.boss_text = ""
        self.mode = "menu"
        self.pictures = {}  # mode -> QPixmap of the player's own game screen
        self.transparent = False  # placing over the real game: draw (almost) nothing

    def set_mode(self, mode):
        self.mode = mode
        self.update()

    def set_picture(self, mode, pixmap):
        if pixmap is None or pixmap.isNull():
            self.pictures.pop(mode, None)
        else:
            self.pictures[mode] = pixmap
        self.update()

    def set_transparent(self, on):
        self.transparent = on
        self.update()

    def set_texts(self, weapon, skill, spell2=""):
        self.weapon_text, self.skill_text, self.spell2_text = weapon, skill, spell2
        self.update()

    def drawBackground(self, p, rect):
        p.setRenderHint(QPainter.Antialiasing)
        if self.transparent:
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.fillRect(rect, QColor(0, 0, 0, 1))  # alpha 1: invisible, but still takes the mouse
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.setPen(QPen(QColor(255, 255, 255, 140), 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(1, 1, W - 2, H - 2))
            if self.mode == "fight":
                self._bar(p, faint=True)
            return
        p.fillRect(rect, QColor("#060606"))  # letterbox around the 16:9 mock
        pic = self.pictures.get(self.mode)
        if pic is not None:
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.drawPixmap(QRectF(0, 0, W, H), pic, QRectF(pic.rect()))
            return
        if self.mode != "menu":
            self._other(p)
            return
        g = QLinearGradient(0, 0, 0, H)
        g.setColorAt(0, QColor("#101215"))
        g.setColorAt(1, QColor("#07080a"))
        p.fillRect(QRectF(0, 0, W, H), g)
        v = QRadialGradient(W * 0.32, H * 0.38, W * 0.55)
        v.setColorAt(0, QColor(70, 66, 58, 45))
        v.setColorAt(1, QColor(0, 0, 0, 0))
        p.fillRect(QRectF(0, 0, W, H), v)
        gold, text, dim = QColor("#c8b68a"), QColor("#e6dfcf"), QColor("#8a8475")
        serif, sans = QFont("Georgia"), QFont("Segoe UI")

        # title bar: "Equipment" with the F1 / F2 page tabs under it
        serif.setPixelSize(34)
        p.setFont(serif)
        p.setPen(text)
        p.drawText(QRectF(105, 120, 400, 46), Qt.AlignVCenter | Qt.AlignLeft, tr("Equipment"))
        p.setPen(QPen(QColor(200, 182, 138, 90), 1))
        p.drawLine(QPointF(100, 168), QPointF(1200, 168))
        sans.setPixelSize(18)
        p.setFont(sans)
        for i, x in enumerate((112, 470)):
            chip = QRectF(x, 175, 34, 22)
            p.setPen(QPen(dim, 1))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(chip, 3, 3)
            p.setPen(dim)
            p.drawText(chip, Qt.AlignCenter, f"F{i + 1}")
        # inventory grid (x 105-500, y 265-720)
        cw, ch = 92, 86
        for r in range(5):
            for c in range(4):
                cell = QRectF(105 + c * 100, 265 + r * 92, cw, ch)
                p.fillRect(cell, QColor(20, 21, 24, 230))
                p.setPen(QPen(QColor(80, 75, 64, 160), 1.2))
                p.setBrush(Qt.NoBrush)
                p.drawRect(cell)
                if (r * 4 + c) % 5 not in (3, 4):
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(140, 132, 112, 60))
                    p.drawRoundedRect(cell.adjusted(22, 16, -22, -16), 6, 6)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(gold, 3))
        p.drawRect(QRectF(105, 265, cw, ch).adjusted(-3, -3, 3, 3))

        # detail panel (x 600-1200, y 230-545)
        panel = QRectF(600, 230, 600, 315)
        p.fillRect(panel, QColor(10, 11, 13, 215))
        p.setPen(QPen(QColor(110, 100, 80, 120), 1))
        p.drawRect(panel)
        sans.setPixelSize(17)
        p.setFont(sans)
        p.setPen(dim)
        p.drawText(QPointF(607, 252), tr("Weapon"))
        icon = QRectF(600, 262, 122, 136)  # item picture
        p.fillRect(icon, QColor(28, 28, 30, 240))
        p.setPen(QPen(QColor(120, 110, 90, 150), 1))
        p.drawRect(icon)
        p.setPen(QPen(QColor(170, 160, 140, 140), 5))
        p.drawLine(QPointF(625, 380), QPointF(700, 285))
        serif.setPixelSize(30)
        p.setFont(serif)
        p.setPen(text)
        p.drawText(QRectF(733, 296, 460, 40), Qt.AlignVCenter | Qt.AlignLeft, self.weapon_text)
        sans.setPixelSize(19)
        p.setFont(sans)
        p.setPen(dim)
        p.drawText(QPointF(735, 357), tr("Attack") + "   " + "66")
        p.drawText(QPointF(735, 390), tr("Status"))
        p.setPen(QPen(QColor(200, 182, 138, 60), 1))
        p.drawLine(QPointF(615, 408), QPointF(1185, 408))
        # skill / first spell row: icon 630-678 x 422-478, name from x 685
        for y, t in ((422, self.skill_text), (484, self.spell2_text)):
            ic = QRectF(630, y, 48, 52 if y == 422 else 40)
            p.fillRect(ic, QColor(36, 32, 44, 230))
            p.setPen(QPen(QColor(150, 128, 190, 150), 1))
            p.drawRect(ic)
            if t:
                sans.setPixelSize(24 if y == 422 else 21)
                p.setFont(sans)
                p.setPen(text)
                p.drawText(QRectF(688, y, 500, ic.height()), Qt.AlignVCenter | Qt.AlignLeft, t)
        p.setPen(QPen(QColor(110, 100, 80, 90), 1))
        p.drawRect(QRectF(630, 508, 22, 14))  # small marker row at y~515
        # button hints
        sans.setPixelSize(18)
        p.setFont(sans)
        p.setPen(QColor(200, 190, 170, 130))
        p.drawText(QRectF(1000, 1000, 860, 30), Qt.AlignRight | Qt.AlignVCenter,
                   "Ⓐ " + tr("Select") + "     Ⓑ " + tr("Back"))


    def _bar(self, p, faint=False):
        b = self.BAR
        if faint:
            p.setPen(QPen(QColor(255, 120, 90, 170), 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(b)
            return
        f = QFont("Georgia")
        f.setPixelSize(24)
        p.setFont(f)
        p.setPen(QColor("#e6dfcf"))
        p.drawText(QPointF(b.left(), b.top() - 8), self.boss_text or "Tree Sentinel")
        p.fillRect(b, QColor(30, 30, 30, 200))
        hp = b.adjusted(0, 0, -260, 0)
        p.fillRect(hp.adjusted(0, 0, 0, -3), QColor(96, 40, 20))
        p.fillRect(QRectF(hp.left(), hp.bottom() - 3, hp.width(), 3), QColor(196, 148, 136))

    def _other(self, p):
        """Simple stand-ins for character selection, the in-run map and a boss fight."""
        g = QLinearGradient(0, 0, 0, H)
        g.setColorAt(0, QColor("#1a1d22") if self.mode != "fight" else QColor("#2b3324"))
        g.setColorAt(1, QColor("#07080a"))
        p.fillRect(QRectF(0, 0, W, H), g)
        f = QFont("Georgia")
        dim = QColor("#8a8475")
        if self.mode == "map":
            panel = QRectF(1090, 170, 740, 745)  # the in-run map, right side of the screen
            p.fillRect(panel, QColor(120, 140, 170, 70))
            p.setPen(QPen(QColor(170, 190, 220, 160), 2))
            p.drawRect(panel)
            p.setBrush(QColor(196, 170, 120, 150))
            p.setPen(Qt.NoPen)
            p.drawEllipse(panel.center(), 330, 330)
            f.setPixelSize(30)
            p.setFont(f)
            p.setPen(dim)
            p.drawText(QRectF(160, 140, 400, 40), Qt.AlignLeft, tr("Map"))
        else:
            self._bar(p)


class _Resizable(QGraphicsObject):
    """A movable rectangle that can be resized from any edge or corner."""
    changed = Signal()

    def __init__(self, x, y, w, h, keep_aspect=False):
        super().__init__()
        self._r = QRectF(0, 0, w, h)
        self.keep_aspect = keep_aspect
        self.setPos(x, y)
        self.setFlags(QGraphicsItem.ItemIsMovable | QGraphicsItem.ItemIsSelectable |
                      QGraphicsItem.ItemSendsGeometryChanges)
        self.setAcceptHoverEvents(True)
        self._edge = None
        self._hover = False

    def boundingRect(self):
        return self._r.adjusted(-EDGE, -EDGE - 34, EDGE, EDGE)

    def shape(self):
        p = QPainterPath()
        p.addRect(self._r.adjusted(-EDGE / 2, -EDGE / 2, EDGE / 2, EDGE / 2))
        return p

    def scene_rect(self):
        return QRectF(self.pos(), self._r.size())

    def set_scene_rect(self, r):
        self.prepareGeometryChange()
        self._r = QRectF(0, 0, r.width(), r.height())
        self.setPos(r.topLeft())

    def _edge_at(self, pos):
        r = self._r
        e = ""
        if abs(pos.y() - r.top()) < EDGE / 1.5:
            e += "t"
        elif abs(pos.y() - r.bottom()) < EDGE / 1.5:
            e += "b"
        if abs(pos.x() - r.left()) < EDGE / 1.5:
            e += "l"
        elif abs(pos.x() - r.right()) < EDGE / 1.5:
            e += "r"
        if self.keep_aspect and e not in ("br", "bl", "tr", "tl"):
            return None
        return e or None

    _CURSORS = {"t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor, "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor,
                "tl": Qt.SizeFDiagCursor, "br": Qt.SizeFDiagCursor, "tr": Qt.SizeBDiagCursor,
                "bl": Qt.SizeBDiagCursor}

    def hoverMoveEvent(self, e):
        edge = self._edge_at(e.pos())
        movable = bool(self.flags() & QGraphicsItem.ItemIsMovable)
        self.setCursor(self._CURSORS.get(edge, Qt.SizeAllCursor if movable else Qt.ArrowCursor))

    def hoverEnterEvent(self, e):
        self._hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self._hover = False
        self.unsetCursor()
        self.update()

    def mousePressEvent(self, e):
        self._edge = self._edge_at(e.pos()) if e.button() == Qt.LeftButton else None
        if self._edge:
            self._start = (self.scene_rect(), e.scenePos())
            self.setSelected(True)
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not self._edge:
            return super().mouseMoveEvent(e)
        r0, p0 = self._start
        d = e.scenePos() - p0
        r = QRectF(r0)
        mw, mh = self.min_size()
        if self.keep_aspect:
            sx = (r0.width() + (d.x() if "r" in self._edge else -d.x())) / r0.width()
            sy = (r0.height() + (d.y() if "b" in self._edge else -d.y())) / r0.height()
            f = max(min(max(sx, sy), self.max_factor(r0)), mw / r0.width())
            nw, nh = r0.width() * f, r0.height() * f
            r.setWidth(nw)
            r.setHeight(nh)
            if "l" in self._edge:
                r.moveRight(r0.right())
            if "t" in self._edge:
                r.moveBottom(r0.bottom())
        else:
            if "l" in self._edge:
                r.setLeft(min(r0.right() - mw, max(0, r0.left() + d.x())))
            if "r" in self._edge:
                r.setRight(max(r0.left() + mw, min(W, r0.right() + d.x())))
            if "t" in self._edge:
                r.setTop(min(r0.bottom() - mh, max(0, r0.top() + d.y())))
            if "b" in self._edge:
                r.setBottom(max(r0.top() + mh, min(H, r0.bottom() + d.y())))
        self.apply_rect(r)
        self.changed.emit()

    def mouseReleaseEvent(self, e):
        if self._edge:
            self._edge = None
            self.changed.emit()
        else:
            super().mouseReleaseEvent(e)

    def apply_rect(self, r):
        self.set_scene_rect(r)

    def min_size(self):
        return 40.0, 18.0

    def max_factor(self, r0):
        return 10.0

    def itemChange(self, change, value):
        if change == QGraphicsItem.ItemPositionChange:
            x = min(max(value.x(), 0.0), W - self._r.width())
            y = min(max(value.y(), 0.0), H - self._r.height())
            return QPointF(x, y)
        if change == QGraphicsItem.ItemPositionHasChanged:
            self.changed.emit()
        return super().itemChange(change, value)

    def _handles(self, p, color):
        r = self._r
        p.setPen(QPen(QColor("#111111"), 1))
        p.setBrush(QColor(color))
        if self.keep_aspect:  # bigger corner handles on cards
            for c in (r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()):
                p.drawRect(QRectF(c.x() - 7, c.y() - 7, 14, 14))
            return
        pts = [r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()]
        if not self.keep_aspect:
            pts += [QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()),
                    QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y())]
        for c in pts:
            p.drawRect(QRectF(c.x() - HANDLE / 2, c.y() - HANDLE / 2, HANDLE, HANDLE))

    def _label(self, p, text, color):
        f = QFont("Segoe UI")
        f.setPixelSize(20)
        f.setBold(True)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(text) + 16
        chip = QRectF(self._r.left(), self._r.top() - 30, tw, 26)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(color))
        p.drawRoundedRect(chip, 4, 4)
        p.setPen(QColor("#15130f"))
        p.drawText(chip, Qt.AlignCenter, text)


class BoxItem(_Resizable):
    """A read area: the only part of the screen the app looks at."""

    def __init__(self, key, label, color, frac):
        fx, fy, fw, fh = frac
        super().__init__(fx * W, fy * H, fw * W, fh * H)
        self.key, self.label, self.color = key, label, color
        self.setZValue(2)
        self.locked = False

    def set_locked(self, on):
        self.locked = on
        self.setFlag(QGraphicsItem.ItemIsMovable, not on)
        self.setFlag(QGraphicsItem.ItemIsSelectable, not on)
        self.setAcceptHoverEvents(not on)
        self.setSelected(False)
        self.update()

    def frac(self):
        r = self.scene_rect()
        return [r.x() / W, r.y() / H, r.width() / W, r.height() / H]

    def set_frac(self, frac):
        fx, fy, fw, fh = frac
        self.set_scene_rect(QRectF(fx * W, fy * H, fw * W, fh * H))

    def mousePressEvent(self, e):
        if self.locked:
            e.ignore()
            return
        super().mousePressEvent(e)

    def paint(self, p, opt, widget=None):
        c = QColor(self.color)
        if self.locked:
            c.setAlpha(140)
        fill = QColor(c)
        fill.setAlpha(55 if (self._hover or self.isSelected()) else 30)
        p.fillRect(self._r, fill)
        p.setPen(QPen(c, 2.5 if self.isSelected() else 2, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(self._r)
        self._label(p, self.label, self.color)
        if self._hover or self.isSelected():
            self._handles(p, self.color)


class CardItem(_Resizable):
    """The overlay card, drawn with the real renderer. Corner-drag scales it."""

    COLOR = "#5ec8ff"

    def __init__(self, model, style, show, x, y, scale, title=None, color=None):
        self.model, self.style, self.show = model, style, show
        self.title = title or tr("Overlay card")
        if color:
            self.COLOR = color
        self.card_scale = scale
        size = CardRenderer(style, show, scale).size(model)
        super().__init__(x * W, y * H, size.width(), size.height(), keep_aspect=True)
        self.setZValue(3)

    def set_look(self, model=None, style=None, show=None, scale=None):
        if model is not None:
            self.model = model
        if style is not None:
            self.style = style
        if show is not None:
            self.show = show
        if scale is not None:
            self.card_scale = scale
        size = CardRenderer(self.style, self.show, self.card_scale).size(self.model)
        self.set_scene_rect(QRectF(self.pos(), size))

    def apply_rect(self, r):
        base = CardRenderer(self.style, self.show, 1.0).size(self.model).width()
        self.card_scale = max(0.4, min(3.0, r.width() / base))
        size = CardRenderer(self.style, self.show, self.card_scale).size(self.model)
        top_left = QPointF(r.right() - size.width() if "l" in (self._edge or "") else r.left(),
                           r.bottom() - size.height() if "t" in (self._edge or "") else r.top())
        self.set_scene_rect(QRectF(top_left, size))

    def min_size(self):
        base = CardRenderer(self.style, self.show, 1.0).size(self.model).width()
        return base * 0.4, 10.0

    def max_factor(self, r0):
        return min(W / r0.width(), H / r0.height())

    def pos_frac(self):
        return self.pos().x() / W, self.pos().y() / H

    def paint(self, p, opt, widget=None):
        CardRenderer(self.style, self.show, self.card_scale).paint(p, self.model, QPointF(0, 0))
        active = self._hover or self.isSelected()
        c = QColor(self.COLOR)
        if not active:
            c.setAlpha(120)
        p.setPen(QPen(c, 2 if active else 1.2, Qt.DashLine))
        p.setBrush(Qt.NoBrush)
        p.drawRect(self._r)
        if active:
            self._label(p, self.title, self.COLOR)
        self._handles(p, c)  # corner handles always shown: drag one to resize


class LayoutView(QGraphicsView):
    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing | QPainter.SmoothPixmapTransform)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QGraphicsView.NoFrame)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setMinimumSize(480, 270)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fitInView(QRectF(0, 0, W, H), Qt.KeepAspectRatio)

    def showEvent(self, e):
        super().showEvent(e)
        self.fitInView(QRectF(0, 0, W, H), Qt.KeepAspectRatio)


class FullScreenEditor(QWidget):
    """The layout editor filling a whole monitor, so the cards show at their real size on a
    real game screen. Same scene as the settings window: every change shows in both."""

    done = Signal()

    def __init__(self, scene, modes, mode, on_mode, bar_place, screen):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setStyleSheet("background:#000")
        self.scene, self._screen = scene, screen
        self.view = LayoutView(scene)
        self.view.setStyleSheet("border:none; background:#000")
        self.view.setMinimumSize(10, 10)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.view)
        bar = QFrame(self)
        bar.setStyleSheet("QFrame{background:rgba(20,18,15,235);border:1px solid #8a7550;border-radius:8px}"
                          "QLabel{color:#e6dfcf;border:none;background:transparent}"
                          "QPushButton{padding:4px 14px}")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 6, 8, 6)
        bl.addWidget(QLabel(tr("Drag a card to move it; drag a corner square to resize. Esc: done.")))
        self.mode_box = QComboBox()
        for key, text in modes:
            self.mode_box.addItem(text, key)
        self.mode_box.setCurrentIndex(max(0, self.mode_box.findData(mode)))
        self.mode_box.currentIndexChanged.connect(lambda _: on_mode(self.mode_box.currentData()))
        bl.addWidget(self.mode_box)
        self.bar_place = bar_place  # boss line: under or above the bar
        bl.addWidget(bar_place)
        ok = QPushButton(tr("Done"))
        ok.clicked.connect(self.close)
        bl.addWidget(ok)
        self.bar = bar
        self.show_mode(mode)

    def show_mode(self, mode):
        if self.mode_box.currentData() != mode:
            self.mode_box.blockSignals(True)
            self.mode_box.setCurrentIndex(self.mode_box.findData(mode))
            self.mode_box.blockSignals(False)
        self.bar_place.setVisible(mode == "fight")
        self._place_bar()

    def start(self):
        self.setGeometry(self._screen.geometry())
        self.showFullScreen()
        self.activateWindow()
        self.setFocus()

    def _place_bar(self):
        self.bar.adjustSize()
        self.bar.move((self.width() - self.bar.width()) // 2, self.height() - self.bar.height() - 12)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.view.fitInView(QRectF(0, 0, W, H), Qt.KeepAspectRatio)
        self._place_bar()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Escape, Qt.Key_Return, Qt.Key_Enter):
            self.close()
        else:
            super().keyPressEvent(e)

    def closeEvent(self, e):
        self.done.emit()
        super().closeEvent(e)
