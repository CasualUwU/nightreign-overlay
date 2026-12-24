"""Updates from the project's GitHub releases: a quiet check, and a one-click update.

The check asks GitHub for the latest release when the game starts, and otherwise once a day. A new
version is offered when the game starts (nro.update_popup); otherwise it only leaves a mark on the tray
icon and in the settings. Nothing is downloaded until the player clicks Update; the file is then
checked against the SHA-256 GitHub lists for it, swapped with the running exe and started.
Windows lets a running exe be renamed, so no installer or admin rights are needed unless the exe
is in a protected folder.
"""
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from . import REPO_URL, __version__, paths

log = logging.getLogger(__name__)
API = REPO_URL.replace("https://github.com/", "https://api.github.com/repos/") + "/releases/latest"
FILES = REPO_URL + "/releases/download/"
ASSET = "NightreignOverlay.exe"
MAX_SIZE = 600 * 2 ** 20


class Cancelled(Exception):
    pass


@dataclass
class Release:
    version: str
    page: str
    url: str = ""
    size: int = 0
    sha256: str = ""


def number(version):
    """"v1.0.2" -> (1, 0, 2); () for anything else."""
    m = re.fullmatch(r"v?(\d+(?:\.\d+)*)", version.strip())
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def newer(version, than=__version__):
    a, b = number(version), number(than)
    n = max(len(a), len(b))
    return bool(a) and a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def _open(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "NightreignOverlay"}), timeout=30)


def parse(d):
    """Release from GitHub's answer. Without our exe and its checksum only the page can be opened."""
    r = Release(d["tag_name"].lstrip("v"), REPO_URL + "/releases/latest")
    for a in d.get("assets", []):
        digest = a.get("digest") or ""
        if (a.get("name") == ASSET and a.get("browser_download_url", "").startswith(FILES) and
                re.fullmatch(r"sha256:[0-9a-f]{64}", digest) and 0 < a.get("size", 0) <= MAX_SIZE):
            r.url, r.size, r.sha256 = a["browser_download_url"], a["size"], digest[7:]
    return r


def latest():
    with _open(API) as f:
        return parse(json.loads(f.read(2 ** 20)))


def _exe():
    return Path(sys.executable)


def _old(exe):
    return exe.with_name(exe.name + ".old")


def download(rel, dst, progress, cancelled):
    """Download the release's exe to dst and check it."""
    h, done = hashlib.sha256(), 0
    try:
        with open(dst, "wb") as f, _open(rel.url) as r:
            while chunk := r.read(1 << 18):
                if cancelled():
                    raise Cancelled()
                done += len(chunk)
                if done > rel.size:
                    raise OSError("the file is bigger than expected")
                f.write(chunk)
                h.update(chunk)
                progress(done, rel.size)
        if done != rel.size or h.hexdigest() != rel.sha256:
            raise OSError("the file is damaged or incomplete")
    except BaseException:
        dst.unlink(missing_ok=True)
        raise


def swap(new, exe):
    """Put the new exe in the running one's place (which goes to .old), or change nothing."""
    old = _old(exe)
    old.unlink(missing_ok=True)
    os.replace(exe, old)
    try:
        os.replace(new, exe)
    except OSError:
        os.replace(old, exe)
        raise


def restart(exe, args):
    """Start the new exe; it waits for this one to close (see finish)."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")  # don't share this run's unpacked files
    pids = f"{os.getpid()},{os.getppid()}"  # the one-file exe and its starter
    subprocess.Popen([str(exe), "--updated", pids, *args], env=env, close_fds=True, cwd=str(exe.parent))


def finish(pids):
    """First thing the new exe does: wait for the old one to close, then delete it."""
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    for pid in pids.split(","):
        h = k32.OpenProcess(0x00100000, False, int(pid)) if pid.isdigit() else None  # SYNCHRONIZE
        if h:
            k32.WaitForSingleObject(h, 15000)
            k32.CloseHandle(h)


def clean_up():
    """Leftovers of an update next to the exe."""
    if not paths.FROZEN:
        return
    for f in (_old(_exe()), _exe().with_name(_exe().name + ".new")):
        for _ in range(10):
            try:
                f.unlink(missing_ok=True)
                break
            except OSError:
                time.sleep(0.5)


class Updater(QObject):
    """What the app knows about updates, and the background work. state: "" / "checking" /
    "none" / "available" / "downloading" / "failed" (error says why)."""
    changed = Signal()
    progress = Signal(int, int)
    ready = Signal()  # swapped: the app should restart
    DAY = 24 * 3600
    GAME_START = 600  # a game that is restarted right away (a crash) asks only once

    def __init__(self, s, save, parent=None):
        super().__init__(parent)
        self.s, self.save = s, save
        self.state, self.error, self.release, self._cancel = "", "", None, False
        self._timer = QTimer(self, interval=3600 * 1000, timeout=lambda: self.check_if_due())

    def start(self):
        threading.Thread(target=clean_up, daemon=True, name="update-cleanup").start()
        self._timer.start()
        QTimer.singleShot(5000, lambda: self.check_if_due())

    @property
    def available(self):
        return self.release if self.release and newer(self.release.version) else None

    def check_if_due(self, every=DAY):
        if self.s.get("check_updates", True) and abs(time.time() - self.s.get("update_checked", 0)) > every:
            self.check()

    def game_started(self):
        if self.release is None:  # not asked yet since the app was opened
            self.check()
        else:
            self.check_if_due(self.GAME_START)

    def _set(self, state, error=""):
        self.state, self.error = state, error
        self.changed.emit()

    def check(self):
        if self.state in ("checking", "downloading"):
            return
        self._set("checking")

        def run():
            try:
                self.release = latest()
                self.s["update_checked"] = int(time.time())
                log.info("latest release: %s (this is %s)", self.release.version, __version__)
                self._set("available" if self.available else "none")
                self.save()
            except Exception as e:  # offline, GitHub busy: try again next time
                log.info("update check failed: %s", e)
                self._set("available" if self.available else "failed", str(e))
        threading.Thread(target=run, daemon=True, name="update-check").start()

    @property
    def can_install(self):
        return bool(paths.FROZEN and self.available and self.available.url)

    def cancel(self):
        self._cancel = True

    def install(self):
        if not self.can_install or self.state == "downloading":
            return
        self._cancel = False
        self._set("downloading")

        def run():
            exe = _exe()
            new = exe.with_name(exe.name + ".new")
            try:
                download(self.release, new, self.progress.emit, lambda: self._cancel)
                swap(new, exe)
            except Cancelled:
                self._set("available")
            except Exception as e:
                log.warning("update failed: %s", e)
                self._set("available", str(e))
            else:
                log.info("updated to %s, restarting", self.release.version)
                self.ready.emit()
        threading.Thread(target=run, daemon=True, name="update-download").start()
