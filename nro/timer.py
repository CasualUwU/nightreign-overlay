"""When the Night's Tide closes in: the state behind the circle timer.

Days 1 and 2 run on the same clock. The start of the day is worked out from whatever has been seen,
each with its own margin of error:
  * the "DAY I" / "DAY II" banner (about 2 s);
  * the messages when a circle starts to close (about 2 s);
  * the in-game clock in a save file (a few seconds early in the day, up to half a minute late in it).
A new sighting replaces the current one when it is more exact, or when the two can't both be true.
So the timer keeps going when a banner or message is missed, and the next save puts it right.
"""
import logging
import threading
from dataclasses import dataclass

log = logging.getLogger(__name__)

FIRST, FIRST_END, SECOND, SECOND_END = 271.8, 452.1, 662.1, 839.2  # seconds into the day
STAGES = (("first_in", FIRST), ("first_closing", FIRST_END), ("second_in", SECOND), ("second_closing", SECOND_END))


@dataclass(frozen=True)
class Phase:
    """What the timer shows: STAGES key and whole seconds left."""
    key: str
    left: int
    day: int  # 1, 2 or 0 (not known)


class StormClock:
    MORNING, RATE = 6.5 * 3600, 72.86  # the day starts at 06:30; in-game seconds per real second
    HOLD = "m10_00"  # the Roundtable Hold
    FRESH = 60  # an older save says nothing about now
    BANNER_DELAY, MESSAGE_DELAY = 2.0, 0.4  # how long ago the day / the closing began when these are read

    def __init__(self):
        self._lock = threading.Lock()  # sightings come from the scan's threads, phase() from the window's
        self.reset()

    def reset(self):
        with getattr(self, "_lock", threading.Lock()):
            self._stop()
            self._save = None

    def _stop(self, day=0):
        self.day, self.start, self.error = day, None, 0.0

    def stop(self, why):
        """No expedition any more (character selection, back in the Hold, the last day)."""
        with self._lock:
            if self.start is not None:
                log.info("circle timer: off (%s)", why)
            self._stop()

    def _sight(self, start, error, what):
        if self.start is not None:
            off = start - self.start
            if error >= self.error and abs(off) <= error + self.error:
                return
            log.info("circle timer: %s moves the day's start by %+.1f s", what, off)
        else:
            log.info("circle timer: on, from %s", what)
        self.start, self.error = start, error

    def _new_day(self, day, start, error, what):
        self._stop(day)
        if day != 3:
            self._sight(start, error, what)

    def banner(self, day, now):
        with self._lock:
            start = now - self.BANNER_DELAY
            if self.start is not None and day == self.day and now - self.start < 60:
                return  # the same banner again
            self._new_day(day, start, 2.0, f"the DAY {'I' * day} banner")

    def message(self, second, now):
        with self._lock:
            self._sight(now - self.MESSAGE_DELAY - (SECOND if second else FIRST), 2.0,
                        "the second circle's message" if second else "the first circle's message")

    def save(self, c, now):
        """A save file's clock (nro.savefile.SaveClock)."""
        with self._lock:
            before, self._save = self._save, c
            age = now - c.saved_at
            if not 0 <= age <= self.FRESH:
                return
            if c.area == self.HOLD or c.active is False:
                if self.start is not None:
                    log.info("circle timer: off (back in the Roundtable Hold)")
                return self._stop()
            if c.active is None and (before is None or c.seconds == before.seconds):
                return  # can't tell an expedition from the Hold
            if c.seconds < self.MORNING:
                return
            into = (c.seconds - self.MORNING) / self.RATE + age
            start, error = now - into, 3.0 + 0.03 * into
            new_morning = before is not None and before.seconds - c.seconds > 8 * 3600
            if new_morning and (self.start is None or start - self.start > SECOND):
                self._new_day(2 if self.day == 1 else 0, start, error, "a save file (new day)")
            elif self.day != 3 and into < SECOND_END:
                self._sight(start, error, "a save file")

    def phase(self, now):
        """The current Phase, or None: no expedition, or the night's boss is here."""
        with self._lock:
            if self.start is None:
                return None
            into = now - self.start
            for key, end in STAGES:
                if into < end:
                    return Phase(key, int(end - into) + 1, self.day)
            return None

    def expects(self, now):
        """Which rain message can come now: (first, second)."""
        with self._lock:
            if self.start is None:
                return self.day != 3, self.day != 3
            into, room = now - self.start, 15 + self.error
            return abs(into - FIRST) < room, abs(into - SECOND) < room
