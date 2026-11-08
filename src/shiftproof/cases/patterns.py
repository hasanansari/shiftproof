"""When a generated shift can start and how long it can be.

These numbers are choices with a margin and do not come from the configuration, so the
rules stay an outside check of them.
"""

from datetime import time, timedelta
from typing import NamedTuple

BREAK_MINUTES = 30
LONGEST_WITHOUT_BREAK = 270
LONGEST_FOR_YOUNG_WORKERS = 450
MINIMUM_GAP = timedelta(hours=13)


class ShiftPattern(NamedTuple):
    starts_at: time
    working_minutes: int

    def unpaid_break_minutes(self) -> int:
        return BREAK_MINUTES if self.working_minutes > LONGEST_WITHOUT_BREAK else 0

    def length(self) -> timedelta:
        return timedelta(minutes=self.working_minutes + self.unpaid_break_minutes())


OPENING, MIDDLE, CLOSING = time(7), time(10), time(14)

# Whatever ran the day before, a closing shift is far enough from it.
ADULT_PATTERNS = (
    ShiftPattern(OPENING, 240),
    ShiftPattern(OPENING, 450),
    ShiftPattern(OPENING, 540),
    ShiftPattern(MIDDLE, 360),
    ShiftPattern(MIDDLE, 450),
    ShiftPattern(MIDDLE, 540),
    ShiftPattern(CLOSING, 240),
    ShiftPattern(CLOSING, 360),
    ShiftPattern(CLOSING, 450),
)
YOUNG_PATTERNS = tuple(
    pattern
    for pattern in ADULT_PATTERNS
    if pattern.working_minutes <= LONGEST_FOR_YOUNG_WORKERS
)
