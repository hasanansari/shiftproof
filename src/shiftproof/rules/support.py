from collections.abc import Sequence
from datetime import date, timedelta
from typing import Generic, NamedTuple, TypeVar

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import (
    CitedEntry,
    ParameterStatus,
    VersionedEntry,
    WeekStart,
)
from shiftproof.intervals import Interval
from shiftproof.model import Employee, Finding, Severity
from shiftproof.weeks import MONDAY
from shiftproof.workers import WorkerClass, worker_class, young_worker_limits

ValueT = TypeVar("ValueT")


class EntryByAge(NamedTuple, Generic[ValueT]):
    entry: VersionedEntry[object]
    young: ValueT
    adult: ValueT


class Requirement(NamedTuple, Generic[ValueT]):
    value: ValueT
    entries: tuple[CitedEntry, ...]


class WeekShape(NamedTuple):
    first_weekdays: Sequence[int]
    called: str


SHAPE_OF_WEEKS = {
    WeekStart.MONDAY: WeekShape((MONDAY,), "the week of"),
    WeekStart.ANY_DAY: WeekShape(range(7), "the 7 days from"),
}


class Occurrence(NamedTuple):
    employee_id: str
    business_date: date
    span: Interval


def requirement_for(
    employee: Employee,
    on_date: date,
    config: ResolvedConfig,
    by_age: EntryByAge[ValueT],
) -> Requirement[ValueT] | None:
    limits = young_worker_limits(employee, on_date, config)
    adult, young = by_age.entry.cited_for_adults(), by_age.entry.cited_for_young()
    # An adult is asked for less, so a wrong age limit could undo a YOUNG finding but
    # not an ADULT one. CHILD is absent because child employment law is not modelled.
    by_class = {
        WorkerClass.YOUNG: Requirement(by_age.young, (young, *limits)),
        WorkerClass.ADULT: Requirement(by_age.adult, (adult,)),
    }
    return by_class.get(worker_class(employee, on_date, config))


def in_hours_and_minutes(duration: timedelta) -> str:
    hours, minutes = divmod(duration // timedelta(minutes=1), 60)
    return f"{hours}h{minutes:02}m"


def severity_for(*entries: CitedEntry) -> Severity:
    if any(entry.status is ParameterStatus.UNVERIFIED for entry in entries):
        return Severity.NEEDS_REVIEW
    return Severity.VIOLATION


def build_finding(
    rule_id: str,
    occurrence: Occurrence,
    message: str,
    cited: CitedEntry,
    *also_used: CitedEntry,
    in_doubt: bool = False,
) -> Finding:
    severity = severity_for(cited, *also_used)
    return Finding(
        rule_id=rule_id,
        severity=Severity.NEEDS_REVIEW if in_doubt else severity,
        employee_id=occurrence.employee_id,
        business_date=occurrence.business_date,
        span_start=occurrence.span.start,
        span_end=occurrence.span.end,
        message=message,
        citation=cited.source.citation,
    )
