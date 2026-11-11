"""Shortcuts that look at the surface of a rota for traces of how the cases were built.

A probe is no baseline, because it uses what only the builder knows. If its verdicts are
clearly better than those of flag_all, the set gives itself away, and a good score does
not show that an agent knows the rules. No probe compares a gap, an age or a limit, with
one exception. Seven working days in a week are the violation itself, so seven_days
shows how much a set gives away that cannot be hidden.
"""

from collections.abc import Callable, Sequence
from datetime import date, time, timedelta
from typing import NamedTuple
from zoneinfo import ZoneInfo

from shiftproof.cases.mutations import Family
from shiftproof.intervals import working_interval
from shiftproof.model import Rota, Shift
from shiftproof.rest_readings import DAYS_PER_WEEK
from shiftproof.scoring.answers import Claim
from shiftproof.scoring.baselines import Baseline, Method, every_rule_at
from shiftproof.selection import shifts_by_week

LONG_WITHOUT_BREAK = timedelta(hours=4)
LONG_SHIFT = timedelta(hours=8, minutes=45)
EARLY_START, LATE_END = time(6, 30), time(21)
# What a just_under case leaves an adult.
ONE_MINUTE_SHORT = 19


class Trait(NamedTuple):
    """Something about a shift that is odd if a rota has more of it than usual.

    What is usual was read off clean rotas, at the number that tells cases with a
    violation apart from the others best.
    """

    has_it: Callable[[Rota, Shift], bool]
    usual: int = 0

    def odd_shifts(self, rota: Rota) -> Sequence[Shift]:
        shifts = [shift for shift in rota.shifts if self.has_it(rota, shift)]
        return shifts if len(shifts) > self.usual else ()


def _length(shift: Shift) -> timedelta:
    return working_interval(shift).length()


def _has_an_odd_detail(rota: Rota, shift: Shift) -> bool:
    zone, unpaid = ZoneInfo(rota.timezone), shift.unpaid_break_minutes
    start, end = shift.start.astimezone(zone), shift.end.astimezone(zone)
    return (
        not {start.minute, end.minute} <= {0, 30}
        or unpaid not in (0, 20, 30)
        or start.time() == time(6)
        or (unpaid == 0 and _length(shift) > LONG_WITHOUT_BREAK)
    )


def _is_long(_: Rota, shift: Shift) -> bool:
    return _length(shift) > LONG_SHIFT


def _has_a_break_one_minute_short(_: Rota, shift: Shift) -> bool:
    return shift.unpaid_break_minutes == ONE_MINUTE_SHORT


def _starts_early(rota: Rota, shift: Shift) -> bool:
    return shift.start.astimezone(ZoneInfo(rota.timezone)).time() < EARLY_START


def _ends_late(rota: Rota, shift: Shift) -> bool:
    return shift.end.astimezone(ZoneInfo(rota.timezone)).time() > LATE_END


def _is_there(_: Rota, __: Shift) -> bool:
    return True


LONG_SHIFTS = Trait(_is_long, usual=6)
ODD_BREAKS = Trait(_has_a_break_one_minute_short)
EARLY_STARTS = Trait(_starts_early, usual=8)


def _flagging(trait: Trait) -> Baseline:
    def flag(rota: Rota) -> Sequence[Claim]:
        return every_rule_at(
            (shift.employee_id, rota.business_date(shift))
            for shift in trait.odd_shifts(rota)
        )

    return flag


def _claim(rule_id: Family, employee_id: str, day: date) -> Claim:
    return Claim(rule_id=rule_id, employee_id=employee_id, business_date=day)


def _claim_seven_day_weeks(rota: Rota) -> Sequence[Claim]:
    return [
        _claim(Family.WEEKLY_REST, employee.id, monday)
        for employee in rota.employees
        for monday, shifts in shifts_by_week(rota, employee).items()
        if len(set(map(rota.business_date, shifts))) == DAYS_PER_WEEK
    ]


def _guess_one_rule(rota: Rota) -> Sequence[Claim]:
    """Names the rule that the first odd trait points to, so it can be located."""
    guesses = (
        (Family.BREAKS, ODD_BREAKS),
        (Family.YOUNG_HOURS, LONG_SHIFTS),
        (Family.DAILY_REST, EARLY_STARTS),
    )
    for rule_id, trait in guesses:
        if odd_shifts := trait.odd_shifts(rota):
            longest = max(odd_shifts, key=_length)
            return [_claim(rule_id, longest.employee_id, rota.business_date(longest))]
    return ()


def probes() -> tuple[Method, ...]:
    answers = {
        "odd_details": _flagging(Trait(_has_an_odd_detail)),
        "long_shifts": _flagging(LONG_SHIFTS),
        "odd_breaks": _flagging(ODD_BREAKS),
        "late_ends": _flagging(Trait(_ends_late, usual=7)),
        "many_shifts": _flagging(Trait(_is_there, usual=58)),
        "one_rule": _guess_one_rule,
        "seven_days": _claim_seven_day_weeks,
    }
    return tuple(
        Method(name, answer, is_probe=True) for name, answer in answers.items()
    )
