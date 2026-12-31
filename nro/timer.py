"""When the Night's Tide closes in: the state behind the circle timer.

Days 1 and 2 run on the same clock. The start of the day is worked out from whatever has been seen:
  * the "DAY I" / "DAY II" banner;
  * the messages when a circle starts to close;
  * the in-game clock in a save file (within 0.3 s nearly always, measured over 13 days of play).
All of them can be late but not early: the game holds a message back while it shows others (8 s and
more), and a save can be written seconds after its clock was taken. So the earliest start wins.
The timer keeps going when a banner or message is missed, and the next save puts it right.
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
    LATE = 30  # no sighting is later than this: a bigger gap means the current start is wrong
    BANNER_DELAY = {1: 2.0, 2: 5.2, 3: 2.0}  # how long ago the day began when its banner is read (day 2's
    # comes later: 5-6 s, measured over 9 days of play)
    MESSAGE_DELAY = 0.4  # how long ago the closing began when its message is read

    def __init__(self):
        self._lock = threading.Lock()  # sightings come from the scan's threads, phase() from the window's
        self.reset()

    def reset(self):
        with getattr(self, "_lock", threading.Lock()):
            self._stop()
            self._save = None

    def _stop(self, day=0):
        self.day, self.start = day, None

    def stop(self, why):
        """No expedition any more (character selection, back in the Hold, the last day)."""
        with self._lock:
            if self.start is not None:
                log.info("circle timer: off (%s)", why)
            self._stop()

    def _sight(self, start, what):
        if self.start is None:
            log.info("circle timer: on, from %s", what)
        else:
            off = start - self.start
            if 0 <= off <= self.LATE:
                return
            if abs(off) >= 0.5:
                log.info("circle timer: %s moves the day's start by %+.1f s", what, off)
        self.start = start

    def _new_day(self, day, start, what):
        self._stop(day)
        if day != 3:
            self._sight(start, what)

    def banner(self, day, now):
        with self._lock:
            start = now - self.BANNER_DELAY[day]
            if self.start is not None and day == self.day and now - self.start < 60:
                return  # the same banner again
            self._new_day(day, start, f"the DAY {'I' * day} banner")

    def message(self, second, now):
        with self._lock:
            self._sight(now - self.MESSAGE_DELAY - (SECOND if second else FIRST),
                        "the second circle's message" if second else "the first circle's message")

    def save(self, c, now):
        """A save file's clock (nro.savefile.SaveClock)."""
        with self._lock:
            if c.seconds == self.MORNING and not c.area:
                return  # written while loading back to the Hold after a run: not a new day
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
            start = now - into
            new_morning = before is not None and before.seconds - c.seconds > 8 * 3600
            if new_morning and (self.start is None or start - self.start > SECOND):
                self._new_day(2 if self.day == 1 else 0, start, "a save file (new day)")
            elif self.day != 3 and into < SECOND_END:
                self._sight(start, "a save file")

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
            into, room = now - self.start, 20
            return abs(into - FIRST) < room, abs(into - SECOND) < room
