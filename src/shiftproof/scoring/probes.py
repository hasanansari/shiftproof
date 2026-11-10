"""Shortcuts that look for traces of how the cases were built.

A probe is no baseline, because it uses what only the builder knows. If its verdicts are
good, the set gives itself away, and a good verdict score does not show that an agent
knows the rules. A probe claims every rule at once, so it never finds the place of a
violation and is exact only on clean rotas that it leaves alone.
"""

from collections.abc import Callable, Sequence
from datetime import date, time, timedelta
from zoneinfo import ZoneInfo

from shiftproof.cases.patterns import ADULT_PATTERNS
from shiftproof.model import Rota, Shift
from shiftproof.rest_readings import DAYS_PER_WEEK
from shiftproof.scoring.answers import Claim
from shiftproof.scoring.baselines import Baseline, Method, every_rule_at
from shiftproof.selection import shifts_by_week

LONGEST_SHIFT_WITHOUT_BREAK = timedelta(hours=4)


def _seven_day_weeks(rota: Rota) -> list[tuple[str, date]]:
    return [
        (employee.id, monday)
        for employee in rota.employees
        for monday, shifts in shifts_by_week(rota, employee).items()
        if len(set(map(rota.business_date, shifts))) == DAYS_PER_WEEK
    ]


def _is_off_template(rota: Rota, shift: Shift) -> bool:
    day, zone = rota.business_date(shift), ZoneInfo(rota.timezone)
    # The patterns of young workers are among those of adults.
    return all(
        pattern.worked_by(shift.employee_id, day, zone) != shift
        for pattern in ADULT_PATTERNS
    )


def _has_an_odd_detail(rota: Rota, shift: Shift) -> bool:
    """None of this compares a gap, an age or a legal limit."""
    zone, unpaid = ZoneInfo(rota.timezone), shift.unpaid_break_minutes
    start, end = shift.start.astimezone(zone), shift.end.astimezone(zone)
    return (
        not {start.minute, end.minute} <= {0, 30}
        or unpaid not in (0, 20, 30)
        or start.time() == time(6)
        or (unpaid == 0 and shift.end - shift.start > LONGEST_SHIFT_WITHOUT_BREAK)
    )


def _flagging(is_odd: Callable[[Rota, Shift], bool]) -> Baseline:
    def flag(rota: Rota) -> Sequence[Claim]:
        odd_shifts = [
            (shift.employee_id, rota.business_date(shift))
            for shift in rota.shifts
            if is_odd(rota, shift)
        ]
        return every_rule_at([*odd_shifts, *_seven_day_weeks(rota)])

    return flag


def probes() -> tuple[Method, ...]:
    return (
        Method("off_template", _flagging(_is_off_template), is_probe=True),
        Method("odd_details", _flagging(_has_an_odd_detail), is_probe=True),
    )
