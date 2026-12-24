"""The small window that offers a new version when the game starts: one click updates and restarts."""
import win32con
import win32gui
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout, QWidget

from . import APP_NAME, capture
from .i18n import tr


class UpdatePopup(QWidget):
    """Sits at the top right of the game and never takes the keyboard from it. Goes away by itself
    when it is ignored; the next game start offers the update again."""
    SECONDS = 60
    MARGIN = 24

    def __init__(self, updates):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool |
                         Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle(f"{APP_NAME} - update")
        self.updates, self.area = updates, None
        frame = QFrame(self)
        frame.setObjectName("updatePopup")
        frame.setStyleSheet("#updatePopup{background:#1a1712;border:1px solid #8a7550}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        v = QVBoxLayout(frame)
        v.setContentsMargins(16, 12, 16, 12)
        title = QLabel(f"<b>{APP_NAME}</b>")
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setFixedWidth(330)
        self.bar = QProgressBar()
        self.go, self.later = QPushButton(), QPushButton()
        self.go.setObjectName("primary")
        self.go.clicked.connect(self._go)
        self.later.clicked.connect(self._later)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.later)
        row.addWidget(self.go)
        for w in (title, self.text, self.bar):
            v.addWidget(w)
        v.addLayout(row)
        self._timer = QTimer(self, singleShot=True, interval=self.SECONDS * 1000, timeout=self.hide)
        updates.changed.connect(self._refresh)
        updates.progress.connect(self._progress)

    def offer(self, area):
        """Show it in the game's picture `area` (physical pixels)."""
        self.area = area
        self._timer.start()
        self._refresh(show=True)

    def _refresh(self, show=False):
        up, rel = self.updates, self.updates.available
        if not (show or self.isVisible()):
            return
        if not rel:
            return self.hide()
        busy = up.state == "downloading"
        if busy or up.error:
            self._timer.stop()  # being used: stay
        if busy:
            text = tr("Downloading... The overlay restarts by itself when it's done.")
        elif up.error:
            text = tr("The update didn't work, nothing was changed: {err}").format(err=up.error)
        elif rel.size:
            text = tr("Version {version} is out ({size} MB). Your settings are kept.").format(
                version=rel.version, size=round(rel.size / 2 ** 20))
        else:
            text = tr("Version {version} is out.").format(version=rel.version)
        self.text.setText(text)
        self.bar.setVisible(busy)
        self.go.setVisible(not busy)
        self.go.setText(tr("Update") if up.can_install else tr("What's new"))
        self.later.setText(tr("Cancel") if busy else tr("Later"))
        self._place()

    def _progress(self, done, total):
        self.bar.setRange(0, total)
        self.bar.setValue(done)

    def _go(self):
        if self.updates.can_install:
            self.updates.install()
        else:  # running from source, or a release without the exe
            QDesktopServices.openUrl(QUrl(self.updates.available.page))
            self.hide()

    def _later(self):
        if self.updates.state == "downloading":
            self.updates.cancel()
        self.hide()

    def _place(self):
        self.adjustSize()
        first = not self.isVisible()
        self.show()
        hwnd = int(self.winId())
        if first:
            capture.show_in_captures(hwnd, False)  # never read as game text
        for _ in range(2):  # the size can change on a monitor with another scale
            l, t, r, b = win32gui.GetWindowRect(hwnd)
            win32gui.SetWindowPos(hwnd, win32con.HWND_TOPMOST, self.area[2] - (r - l) - self.MARGIN,
                                  self.area[1] + self.MARGIN, 0, 0, win32con.SWP_NOACTIVATE | win32con.SWP_NOSIZE)
