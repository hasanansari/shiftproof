"""The reading of the law is in ASSUMPTIONS.md, A9 to A12, A14, A16, A22 and A25."""

from collections.abc import Iterator, Mapping, Sequence
from datetime import date, timedelta
from typing import NamedTuple

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import YoungWorkerHoursParams
from shiftproof.intervals import Interval, merge_overlapping, working_time
from shiftproof.model import Employee, Finding, Rota, Shift
from shiftproof.rules.registry import register_rule
from shiftproof.rules.support import (
    SHAPE_OF_WEEKS,
    Occurrence,
    build_finding,
    in_hours_and_minutes,
)
from shiftproof.selection import (
    employees_in,
    shifts_by_business_date,
    weeks_with_work,
)
from shiftproof.weeks import window_of_weeks
from shiftproof.workers import WorkerClass, worker_class, young_worker_limits

RULE_ID = "young_hours"

ShiftsByDate = Mapping[date, Sequence[Shift]]


class _Total(NamedTuple):
    business_date: date
    span: Interval
    shifts: Sequence[Shift]
    allowed_hours: int
    counted_over: str

    def worked(self) -> timedelta:
        return sum(map(working_time, self.shifts), timedelta())

    def is_over(self) -> bool:
        return self.worked() > timedelta(hours=self.allowed_hours)


def _days_as_young_worker(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> ShiftsByDate:
    return {
        on_date: shifts
        for on_date, shifts in shifts_by_business_date(rota, employee).items()
        if worker_class(employee, on_date, config) is WorkerClass.YOUNG
    }


def _daily_totals(days: ShiftsByDate, allowed_hours: int) -> Iterator[_Total]:
    for on_date, shifts in days.items():
        span = Interval(start=shifts[0].start, end=shifts[-1].end)
        yield _Total(on_date, span, shifts, allowed_hours, "a day")


def _weekly_totals(
    days: ShiftsByDate, limits: YoungWorkerHoursParams, timezone: str
) -> Iterator[_Total]:
    shape = SHAPE_OF_WEEKS[limits.week_start]
    for first_day, shifts in weeks_with_work(days, shape.first_weekdays):
        span = window_of_weeks(first_day, timezone)
        counted_over = f"{shape.called} {first_day}"
        yield _Total(first_day, span, shifts, limits.max_hours_per_week, counted_over)


def _excesses(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[_Total]:
    days = _days_as_young_worker(rota, employee, config)
    limits = config.young_worker_hours.parameters
    yield from filter(_Total.is_over, _daily_totals(days, limits.max_hours_per_day))
    weeks = filter(_Total.is_over, _weekly_totals(days, limits, rota.timezone))
    # Weeks that overlap share most of their hours, so the longest one speaks for them.
    yield from (max(run, key=_Total.worked) for run in merge_overlapping(weeks))


def _describe(total: _Total) -> str:
    worked = in_hours_and_minutes(total.worked())
    return (
        f"{worked} of working time in {total.counted_over}, "
        f"{total.allowed_hours}h allowed"
    )


def _findings_for(
    rota: Rota, employee: Employee, config: ResolvedConfig
) -> Iterator[Finding]:
    for total in _excesses(rota, employee, config):
        # The worker is youngest on the first day, so no later day of the week can
        # depend on an age limit that this one does not.
        first_day = rota.business_date(total.shifts[0])
        yield build_finding(
            RULE_ID,
            Occurrence(employee.id, total.business_date, total.span),
            _describe(total),
            config.young_worker_hours.cited_for_young(),
            *young_worker_limits(employee, first_day, config),
        )


@register_rule
class YoungHours:
    rule_id = RULE_ID

    def check(self, rota: Rota, jurisdiction_config: ResolvedConfig) -> list[Finding]:
        return [
            finding
            for employee in employees_in(rota, jurisdiction_config.jurisdiction)
            for finding in _findings_for(rota, employee, jurisdiction_config)
        ]
