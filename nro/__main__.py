"""Entry point: python -m nro  (or the built NightreignOverlay.exe)."""
import argparse
import logging
import logging.handlers
import os
import sys
import threading
import zlib


def _args(argv=None):
    ap = argparse.ArgumentParser(prog="NightreignOverlay")
    ap.add_argument("--background", action="store_true", help="start in the tray without opening settings")
    ap.add_argument("--profile", help="use this folder for settings and data (portable / testing)")
    ap.add_argument("--window", help="(testing) read from the window whose title contains this")
    ap.add_argument("--always", action="store_true", help="(testing) scan even when the game isn't in front")
    ap.add_argument("--seconds", type=float, help="(testing) quit after this many seconds")
    ap.add_argument("--settings", action="store_true", help="open the settings window right away")
    ap.add_argument("--page", help="(testing) settings page to open")
    ap.add_argument("--screenshot", help="(testing) save the settings window to this PNG and quit")
    ap.add_argument("--test-uninstall", action="store_true", help=argparse.SUPPRESS)  # (testing) with --profile only
    ap.add_argument("--updated", help=argparse.SUPPRESS)  # set by an update: the old app's process ids
    ap.add_argument("--test-update", help=argparse.SUPPRESS)  # (testing) with --profile only: swap in this exe
    ap.add_argument("--debug", action="store_true")
    return ap.parse_args(argv)


class _SessionLog(logging.FileHandler):
    """One log file per run; the last KEEP runs are kept (.log = this run, .log.1 the one before...).
    A log that reaches MAX bytes drops its older half and goes on, so a long session can't fill
    the disk and the newest lines are always there. The run's first line (the version) stays."""
    KEEP, MAX = 3, 1_000_000

    def __init__(self, path):
        import os
        for i in range(self.KEEP - 1, 0, -1):  # .log.1 -> .log.2, .log -> .log.1
            src = path.with_name(path.name + (f".{i - 1}" if i > 1 else ""))
            dst = path.with_name(f"{path.name}.{i}")
            try:
                if src.exists():
                    os.replace(src, dst)
            except OSError:  # another copy of the app has it open
                pass
        for old in path.parent.glob(path.name + ".*"):  # older runs (and the old size-based files)
            try:
                if not old.suffix[1:].isdigit() or int(old.suffix[1:]) >= self.KEEP:
                    old.unlink()
            except OSError:
                pass
        super().__init__(path, mode="w", encoding="utf8")

    def emit(self, record):
        super().emit(record)
        try:
            if self.stream and self.stream.tell() > self.MAX:
                self._drop_oldest()
        except (OSError, ValueError):
            pass

    def _drop_oldest(self):
        self.flush()
        with open(self.baseFilename, "rb") as f:
            first = f.readline()
            f.seek(-self.MAX // 2, 2)
            f.readline()  # the rest of a cut line
            newest = f.read()
        self.stream.seek(0)
        self.stream.truncate()
        self.stream.write((first + b"... older lines dropped ...\n" + newest).decode("utf8", "replace").replace("\r\n", "\n"))
        self.flush()


def _logging(debug):
    from . import paths
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    root = logging.getLogger()
    root.setLevel(logging.DEBUG if debug else logging.INFO)
    fh = _SessionLog(paths.log_dir() / "nightreign_overlay.log")
    fh.setFormatter(fmt)
    root.addHandler(fh)
    if sys.stderr is not None:  # no console in the windowed build
        sh = logging.StreamHandler()
        sh.setFormatter(fmt)
        root.addHandler(sh)

    def hook(t, v, tb):
        logging.getLogger("crash").critical("unhandled error", exc_info=(t, v, tb))
    sys.excepthook = hook
    threading.excepthook = lambda a: hook(a.exc_type, a.exc_value, a.exc_traceback)


def main(argv=None):
    a = _args(argv)
    from . import paths
    if a.profile:
        paths.set_profile(a.profile)
    if a.updated:
        from . import updates
        updates.finish(a.updated)
    _logging(a.debug)
    log = logging.getLogger("nro")

    from PySide6.QtCore import QTimer, Qt
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import QApplication

    from . import APP_ID, APP_NAME, __version__
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)

    # one copy at a time: a second launch just opens the first one's settings
    server_name = f"{APP_ID}-{os.environ.get('USERNAME', 'user')}"
    if paths.user_root() != paths.DEFAULT_USER:  # a separate profile (--profile / NRO_PROFILE) runs separately
        server_name += "-%08x" % zlib.crc32(str(paths.user_root()).lower().encode())
    sock = QLocalSocket()
    sock.connectToServer(server_name)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(server_name)
    server = QLocalServer()
    server.listen(server_name)

    log.info("%s %s starting (data: %s)", APP_NAME, __version__, paths.user_root())
    from .app import Controller, set_low_priority
    from .settings_ui import apply_theme
    set_low_priority()
    apply_theme(app)
    ctrl = Controller(a)

    def on_conn():
        c = server.nextPendingConnection()
        c.readyRead.connect(lambda: ctrl.open_settings())
    server.newConnection.connect(on_conn)

    ctrl.start()
    if a.screenshot:  # (testing) never pop up on the main monitor: open on another one if there is one
        others = [x for x in app.screens() if x != app.primaryScreen()]
        if others:
            from .settings_ui import SettingsWindow
            ctrl.settings_window = SettingsWindow(ctrl)
            ctrl.settings_window.move(others[0].availableGeometry().topLeft())
    if a.settings or a.page:
        ctrl.open_settings(a.page)
    if a.screenshot:
        def shot():
            w = ctrl.settings_window
            full = getattr(w, "_full", None)
            logging.getLogger("nro").info("test shot of the window at %s", (full or w).geometry().getRect())
            (full or w).grab().save(a.screenshot)
            ctrl.quit()
        if a.page and a.page.endswith(":full"):  # (testing) the full-screen editor, on a second monitor if any
            def full():
                w = ctrl.settings_window
                w._edit_full()
            QTimer.singleShot(700, full)
        QTimer.singleShot(1500, shot)
    if a.test_uninstall and a.profile:  # never on the real data folder; the start-with-Windows entry is kept
        QTimer.singleShot(3000, lambda: ctrl.uninstall(keep_autostart=True))
    if a.test_update and a.profile:
        from pathlib import Path
        from . import updates
        QTimer.singleShot(3000, lambda: (updates.swap(Path(a.test_update), Path(sys.executable)), ctrl.restart_updated()))
    if a.seconds:
        QTimer.singleShot(int(a.seconds * 1000), ctrl.quit)
    rc = app.exec()
    # Settings are already saved by Controller.quit(). Exit hard so a worker thread
    # still inside native OCR code can't hold up interpreter shutdown.
    logging.shutdown()
    os._exit(rc)


if __name__ == "__main__":
    sys.exit(main())
