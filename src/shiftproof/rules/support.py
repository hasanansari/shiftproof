from datetime import date
from typing import NamedTuple, Protocol

from shiftproof.config.schema import ParameterStatus, Source
from shiftproof.intervals import Interval
from shiftproof.model import Finding, Severity


class SourcedEntry(Protocol):
    @property
    def status(self) -> ParameterStatus: ...

    @property
    def source(self) -> Source: ...


class Occurrence(NamedTuple):
    employee_id: str
    business_date: date
    span: Interval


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
) -> Finding:
    return Finding(
        rule_id=rule_id,
        severity=severity_for(cited, *also_used),
        employee_id=occurrence.employee_id,
        business_date=occurrence.business_date,
        span_start=occurrence.span.start,
        span_end=occurrence.span.end,
        message=message,
        citation=cited.source.citation,
    )
