from datetime import date, timedelta
from typing import Generic, NamedTuple, Protocol, TypeVar

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import ParameterStatus, Source
from shiftproof.intervals import Interval
from shiftproof.model import Employee, Finding, Severity
from shiftproof.workers import WorkerClass, worker_class, young_worker_limits

ValueT = TypeVar("ValueT")


class SourcedEntry(Protocol):
    @property
    def status(self) -> ParameterStatus: ...

    @property
    def source(self) -> Source: ...


class EntryByAge(NamedTuple, Generic[ValueT]):
    entry: SourcedEntry
    young: ValueT
    adult: ValueT


class Requirement(NamedTuple, Generic[ValueT]):
    value: ValueT
    entries: tuple[SourcedEntry, ...]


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
    # An adult is asked for less, so a wrong age limit could undo a YOUNG finding but
    # not an ADULT one. CHILD is absent because child employment law is not modelled.
    by_class = {
        WorkerClass.YOUNG: Requirement(by_age.young, (by_age.entry, *limits)),
        WorkerClass.ADULT: Requirement(by_age.adult, (by_age.entry,)),
    }
    return by_class.get(worker_class(employee, on_date, config))


def in_hours_and_minutes(duration: timedelta) -> str:
    hours, minutes = divmod(duration // timedelta(minutes=1), 60)
    return f"{hours}h{minutes:02}m"


def severity_for(*entries: SourcedEntry) -> Severity:
    if any(entry.status is ParameterStatus.UNVERIFIED for entry in entries):
        return Severity.NEEDS_REVIEW
    return Severity.VIOLATION


def build_finding(
    rule_id: str,
    occurrence: Occurrence,
    message: str,
    cited: SourcedEntry,
    *also_used: SourcedEntry,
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
