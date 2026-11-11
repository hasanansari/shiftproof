"""Draws one shift, for the generator and for a day off that a mutation fills.

Times vary by the minute, and a limit is met exactly in a real share of the draws. If
clean shifts were tidier than that, a changed one would stand out (decision 106).
"""

from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from random import Random
from typing import NamedTuple, Self
from zoneinfo import ZoneInfo

from shiftproof.cases.draws import pick
from shiftproof.cases.limits import ADULT, YOUNG, Limits
from shiftproof.intervals import Interval, clip
from shiftproof.model import Shift

MINUTE = timedelta(minutes=1)

# Night work by young workers has limits that no rule checks (decision 87).
DAYTIME_STARTS, DAYTIME_ENDS = time(6), time(22)

# After two short shifts with a short night between them, the rest of the day could be
# long enough for daily rest (A7). From 3 hours on it never is in a day of 24 hours.
SHORTEST_WORK = 180
LONGEST_BREAK = 45

EXACT_SHARE = 0.1
# Daily rest decides the start of about one shift in three, so this makes about one in
# ten of all gaps between two working days exactly as long as the law asks for.
EXACT_REST_SHARE = 0.3


class WorkTerms(NamedTuple):
    """The bounds of what is drawn. Work and breaks are in minutes."""

    limits: Limits
    longest_day: int
    longest_week: int
    longest_optional_break: int
    days_off: Sequence[int]

    def spread_over(self, working_days: int) -> Self:
        longest_day = min(self.longest_day, self.longest_week // working_days)
        return self._replace(longest_day=longest_day)

    def shortest_and_longest_break(self, work: int) -> tuple[int, int]:
        if work * MINUTE > self.limits.longest_work_without_break:
            return self.limits.break_minutes, LONGEST_BREAK
        return 0, self.longest_optional_break


# No rule here checks an adult's 48 hours a week, so clean rotas stay within them
# (decision 111).
ADULT_TERMS = WorkTerms(
    ADULT,
    longest_day=570,
    longest_week=48 * 60,
    longest_optional_break=45,
    days_off=(1, 2, 3),
)
YOUNG_TERMS = WorkTerms(
    YOUNG,
    longest_day=480,
    longest_week=40 * 60,
    longest_optional_break=30,
    days_off=(2, 3),
)


class Opening(NamedTuple):
    """The part of a day in which someone can work."""

    window: Interval
    zone: ZoneInfo
    starts_after_rest: bool


def daytime_of(day: date, zone: ZoneInfo) -> Interval:
    return Interval(
        start=datetime.combine(day, DAYTIME_STARTS, zone),
        end=datetime.combine(day, DAYTIME_ENDS, zone),
    )


def opening_on(day: date, zone: ZoneInfo, free: Interval, rest: timedelta) -> Opening:
    """Leaves the rest at both ends of the free stretch that holds the day."""
    daytime = daytime_of(day, zone)
    rested = Interval(start=free.start + rest, end=free.end - rest)
    return Opening(clip(daytime, rested), zone, rested.start > daytime.start)


def _slack(most: int, exact_share: float, random: Random) -> int:
    is_exact = random.random() < exact_share
    return 0 if is_exact or most == 0 else pick(range(1, most + 1), random)


def draw_shift(
    employee_id: str, terms: WorkTerms, opening: Opening, random: Random
) -> Shift:
    room = opening.window.length() // MINUTE
    longest = min(terms.longest_day, room - LONGEST_BREAK)
    work = longest - _slack(longest - SHORTEST_WORK, EXACT_SHARE, random)
    shortest_break, longest_break = terms.shortest_and_longest_break(work)
    spare = longest_break - shortest_break
    unpaid = shortest_break + _slack(spare, EXACT_SHARE, random)
    share = EXACT_REST_SHARE if opening.starts_after_rest else EXACT_SHARE
    wait = _slack(room - work - unpaid, share, random)
    start = opening.window.start + wait * MINUTE
    return Shift(
        employee_id=employee_id,
        start=start.astimezone(opening.zone),
        end=(start + (work + unpaid) * MINUTE).astimezone(opening.zone),
        unpaid_break_minutes=unpaid,
    )
