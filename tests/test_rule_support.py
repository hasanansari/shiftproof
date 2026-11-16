from datetime import date, datetime

from shiftproof.config.resolve import resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.intervals import Interval
from shiftproof.model import Finding, Severity
from shiftproof.rules.support import Occurrence, build_finding, severity_for

BEFORE_AMENDMENT = date(2005, 1, 1)
AFTER_AMENDMENT = date(2015, 1, 1)
SPAN = Interval(
    start=datetime.fromisoformat("2026-11-02T09:00Z"),
    end=datetime.fromisoformat("2026-11-03T09:00Z"),
)
OCCURRENCE = Occurrence("e1", date(2026, 11, 2), SPAN)


def test_only_an_unverified_entry_needs_review(zz_config: JurisdictionConfig) -> None:
    verified = resolve(zz_config, BEFORE_AMENDMENT).daily_rest.cited_for_adults()
    unverified = resolve(zz_config, AFTER_AMENDMENT).daily_rest.cited_for_adults()
    assert severity_for(verified) is Severity.VIOLATION
    assert severity_for(unverified) is Severity.NEEDS_REVIEW
    assert severity_for(verified, unverified) is Severity.NEEDS_REVIEW


def test_finding_cites_the_first_entry(zz_config: JurisdictionConfig) -> None:
    entries = resolve(zz_config, AFTER_AMENDMENT)
    finding = build_finding(
        "rule",
        OCCURRENCE,
        "message",
        entries.breaks.cited_for_adults(),
        entries.daily_rest.cited_for_adults(),
    )
    assert finding == Finding(
        rule_id="rule",
        severity=Severity.NEEDS_REVIEW,
        employee_id="e1",
        business_date=date(2026, 11, 2),
        span_start=SPAN.start,
        span_end=SPAN.end,
        message="message",
        citation="Invented Act",
    )


def test_finding_in_doubt_needs_review(zz_config: JurisdictionConfig) -> None:
    verified = resolve(zz_config, BEFORE_AMENDMENT).daily_rest.cited_for_adults()
    finding = build_finding("rule", OCCURRENCE, "message", verified, in_doubt=True)
    assert finding.severity is Severity.NEEDS_REVIEW
