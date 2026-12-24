"""The in-game clock from the player's own save file, for the circle timer.

The game writes its save every so often during an expedition, and each save holds the time of day in
the Lands Between, so any write tells how far into the day it is. The file is only ever read: it
is opened so that the game can still write, replace or delete it, read in one go and closed.

Format (BND4 with 14 AES-CBC entries, the first ten are characters): worked out by the
soulsmodding community, see github.com/Hapfel1/er-save-manager.
"""
import hashlib
import logging
import os
import struct
import threading
import time
import zlib
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)
KEY = bytes.fromhex("18f6326605bd178a5524523ac0a0c609")
FOLDER = Path(os.environ.get("APPDATA", "")) / "Nightreign"
CHARACTERS = 10


class SaveError(ValueError):
    """The file is being written right now, or isn't laid out the way we know."""


@dataclass(frozen=True)
class SaveClock:
    """What one save says. seconds: time of day; active: in an expedition (None: can't tell)."""
    seconds: int
    play_ms: int
    saved_at: float
    active: object = None
    area: str = ""  # map the character is on, e.g. "m10_00" ("" when loading or unknown)


def read_shared(path):
    """The whole file, without ever getting in the game's way."""
    import pywintypes
    import win32con
    import win32file
    try:
        h = win32file.CreateFile(str(path), win32con.GENERIC_READ,
                                 win32con.FILE_SHARE_READ | win32con.FILE_SHARE_WRITE | win32con.FILE_SHARE_DELETE,
                                 None, win32con.OPEN_EXISTING, win32con.FILE_FLAG_SEQUENTIAL_SCAN, None)
        try:
            return bytes(win32file.ReadFile(h, win32file.GetFileSize(h))[1])
        finally:
            h.Close()
    except pywintypes.error as e:
        raise SaveError(str(e)) from None


def entries(raw):
    """The encrypted bytes of each character."""
    if raw[:4] != b"BND4" or len(raw) < 0x40 + 32 * CHARACTERS:
        raise SaveError("not a save file")
    for i in range(CHARACTERS):
        size, _, offset = struct.unpack_from("<iii", raw, 0x40 + 32 * i + 8)
        if size < 64 or size % 16 or offset < 0 or offset + size > len(raw):
            raise SaveError("incomplete save file")
        yield raw[offset:offset + size]


def decrypt(entry):
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    data = Cipher(algorithms.AES(KEY), modes.CBC(entry[:16])).decryptor().update(entry[16:])
    if hashlib.md5(data[4:-28]).digest() != data[-28:-12]:  # also catches a half-written file
        raise SaveError("checksum doesn't match")
    return data


class Character:
    """One decrypted character slot."""
    OWNER = b"\x01\x00\x10\x01"  # upper half of a Steam id: it follows the clock
    ITEMS, ITEM_SIZES = 5120, {0x8: 88, 0x9: 16, 0xC: 80}  # the item list before the name, sizes by kind
    AREA_BACK = 0x2004F  # the character's place on the map sits this far before the clock (version 0x134)

    def __init__(self, data):
        self.data = data
        self.version, = struct.unpack_from("<I", data, 4)
        self.play_ms, = struct.unpack_from("<I", data, 12)

    def _name_at(self):
        at = 0x14
        for _ in range(self.ITEMS):
            handle, = struct.unpack_from("<I", self.data, at)
            at += self.ITEM_SIZES.get(handle >> 28, 8)
        return at + 0x94

    def _clock_at(self, start):
        """Where hour, minute, second are stored: the one place that looks like the clock block."""
        found, at = [], self.data.find(self.OWNER, start)
        while at != -1:
            c = at - 32  # hour minute second | version version flag 0 | Steam id
            if c - 4 >= start:
                zero, h, m, s, v1, v2, flag, pad = struct.unpack_from("<8I", self.data, c - 4)
                if (zero == pad == 0 and h < 24 and m < 60 and s < 60 and flag < 2 and
                        0 < v1 <= self.version and 0 < v2 <= self.version):
                    found.append(c)
            at = self.data.find(self.OWNER, at + 1)
        if len(found) != 1:
            raise SaveError(f"clock not found ({len(found)} places)")
        return found[0]

    def _active(self, name):
        """Expedition marker near the name: on during one, off in the Roundtable Hold."""
        m = self.data[name + 66:name + 80]
        if m[:8] != bytes(7) + b"\x0e" or m[9:] != bytes.fromhex("008cc30000"):
            return None
        return {14: True, 0: False}.get(m[8])

    def _area(self, clock):
        at = clock - self.AREA_BACK
        if self.version != 0x134 or at < 0 or self.data[at + 4:at + 8] != bytes(4):
            return ""
        block, area = self.data[at + 2], self.data[at + 3]
        return f"m{area:02}_{block:02}" if 0 < area < 100 and block < 100 else ""

    def clock(self, saved_at):
        try:
            name = self._name_at()
            c = self._clock_at(name)
            h, m, s = struct.unpack_from("<3I", self.data, c)
        except struct.error:
            raise SaveError("unknown character layout") from None
        seconds, active = h * 3600 + m * 60 + s, self._active(name)
        if active is False and seconds != 6.5 * 3600:  # in the Hold it is always 06:30
            active = None
        return SaveClock(seconds, self.play_ms, saved_at, active, self._area(c))


class SaveWatcher:
    """Notices every write of the save and hands the played character's clock to on_clock, from a
    short-lived thread of its own. Costs one file date check a second."""
    PERIOD = 1.0

    def __init__(self, on_clock, folder=FOLDER):
        self.on_clock, self.folder = on_clock, Path(folder)
        self._last = 0.0
        self._stamp = None  # date of the write already read
        self._pending = None  # a new date: read once it has stopped changing
        self._sums = {}  # character -> checksum of its bytes, to see who changed
        self._play = {}  # character -> play time
        self._thread = None
        self._problem = ""

    def reset(self):
        self._stamp = self._pending = None
        self._sums, self._play = {}, {}

    def _newest(self):
        best = None
        for f in self.folder.glob("*/NR0000.sl2"):
            try:
                t = f.stat().st_mtime_ns
            except OSError:
                continue
            if best is None or t > best[0]:
                best = (t, f)
        return best

    def poll(self):
        now = time.time()
        if now - self._last < self.PERIOD or (self._thread and self._thread.is_alive()):
            return
        self._last = now
        new = self._newest()
        if new is None or new == self._stamp:
            return
        if new != self._pending:
            self._pending = new
            return
        self._stamp = new
        self._thread = threading.Thread(target=self._read, args=(new[1], new[0] / 1e9), daemon=True, name="save-clock")
        self._thread.start()

    def _read(self, path, saved_at):
        try:
            clock = self.read(path, saved_at)
        except SaveError as e:
            if str(e) != self._problem:
                self._problem = str(e)
                log.info("save clock: %s", e)
            return
        except Exception:
            log.exception("save clock failed")
            return
        if clock:
            log.info("save clock %02d:%02d:%02d (saved %.1f s ago, expedition %s, area %s)", clock.seconds // 3600,
                     clock.seconds // 60 % 60, clock.seconds % 60, time.time() - saved_at, clock.active,
                     clock.area or "-")
            self.on_clock(clock)

    def read(self, path, saved_at):
        """The clock of the character being played: the one whose play time went up since the last
        write. None on the first look at a file (nothing to compare with) and when nobody moved."""
        first, moved = not self._sums, None
        for i, e in enumerate(entries(read_shared(path))):
            crc = zlib.crc32(e)
            if self._sums.get(i) == crc:
                continue
            ch = Character(decrypt(e))
            if not first and ch.play_ms > self._play.get(i, 0):
                moved = ch
            self._sums[i], self._play[i] = crc, ch.play_ms
        return moved.clock(saved_at) if moved else None
