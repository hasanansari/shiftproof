"""The reading of the law behind this rule is in ASSUMPTIONS.md, A6 to A10."""

from collections.abc import Iterable, Iterator, Sequence
from datetime import date, timedelta
from operator import attrgetter
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.intervals import (
    Interval,
    longest_free_stretch,
    window_from,
    working_interval,
)
from shiftproof.model import Employee, Finding, Rota, Shift
from shiftproof.rules.registry import register_rule
from shiftproof.rules.support import Occurrence, SourcedEntry, build_finding
from shiftproof.workers import WorkerClass, worker_class, young_worker_limits

RULE_ID = "daily_rest"
WINDOW_LENGTH = timedelta(hours=24)


class _Requirement(NamedTuple):
    hours: int
    entries: tuple[SourcedEntry, ...]


class _RestWindow(NamedTuple):
    business_date: date
    span: Interval
    longest_rest: timedelta
    requirement: _Requirement

    def falls_short(self) -> bool:
        return self.longest_rest < timedelta(hours=self.requirement.hours)


def _requirement(
    employee: Employee, on_date: date, config: ResolvedConfig
) -> _Requirement | None:
    rest = config.daily_rest
    limits = young_worker_limits(employee, on_date, config)
    # Adults need the least rest, so a wrong age limit could undo a YOUNG finding but
    # not an ADULT one. CHILD is absent because child employment law is not modelled.
    by_class = {
        WorkerClass.YOUNG: _Requirement(
            rest.parameters.young_min_hours, (rest, *limits)
        ),
        WorkerClass.ADULT: _Requirement(rest.parameters.adult_min_hours, (rest,)),
    }
    return by_class.get(worker_class(employee, on_date, config))


def _shifts_by_start(rota: Rota, employee: Employee) -> list[Shift]:
    own = (shift for shift in rota.shifts if shift.employee_id == employee.id)
    return sorted(own, key=attrgetter("start"))


def _judged_windows(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_RestWindow]:
    shifts = _shifts_by_start(rota, employee)
    busy = [working_interval(shift) for shift in shifts]
    for shift in shifts:
        on_date = rota.business_date(shift)
        requirement = _requirement(employee, on_date, config)
        if requirement is not None:
            span = window_from(shift.start, WINDOW_LENGTH)
            rest = longest_free_stretch(span, busy)
            yield _RestWindow(on_date, span, rest, requirement)


def _merge_overlapping(windows: Iterable[_RestWindow]) -> list[list[_RestWindow]]:
    groups: list[list[_RestWindow]] = []
    for window in windows:
        # A window excludes its end, so two that only touch do not overlap.
        if groups and window.span.start < groups[-1][-1].span.end:
            groups[-1].append(window)
        else:
            groups.append([window])
    return groups


def _failing_groups(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> list[list[_RestWindow]]:
    windows = _judged_windows(rota, employee, config)
    return _merge_overlapping(window for window in windows if window.falls_short())


def _describe(group: Sequence[_RestWindow]) -> str:
    longest = max(window.longest_rest for window in group)
    hours, minutes = divmod(longest // timedelta(minutes=1), 60)
    return (
        f"longest rest in the 24 hours from a shift start is {hours}h{minutes:02}m, "
        f"{group[0].requirement.hours}h required"
    )


def _to_finding(employee: Employee, group: Sequence[_RestWindow]) -> Finding:
    # The worker is youngest in the first window, so it is the strictest one and the
    # one most likely to need review.
    first, last = group[0], group[-1]
    span = Interval(start=first.span.start, end=last.span.end)
    occurrence = Occurrence(employee.id, first.business_date, span)
    return build_finding(
        RULE_ID, occurrence, _describe(group), *first.requirement.entries
    )


@register_rule
class DailyRest:
    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            _to_finding(employee, group)
            for employee in rota.employees
            if employee.jurisdiction == jurisdiction_config.jurisdiction
            for group in _failing_groups(rota, employee, jurisdiction_config)
        ]
