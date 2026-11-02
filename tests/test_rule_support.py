from datetime import date, datetime

from shiftproof.config.resolve import resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.model import Finding, Severity
from shiftproof.rules.support import build_finding, severity_for

BEFORE_AMENDMENT = date(2005, 1, 1)
AFTER_AMENDMENT = date(2015, 1, 1)
DETAILS = {
    "rule_id": "rule",
    "employee_id": "e1",
    "business_date": date(2026, 11, 2),
    "span_start": datetime.fromisoformat("2026-11-02T09:00Z"),
    "span_end": datetime.fromisoformat("2026-11-03T09:00Z"),
    "message": "message",
}


def test_only_an_unverified_entry_needs_review(zz_config: JurisdictionConfig) -> None:
    verified = resolve(zz_config, BEFORE_AMENDMENT).daily_rest
    unverified = resolve(zz_config, AFTER_AMENDMENT).daily_rest
    assert severity_for(verified) is Severity.VIOLATION
    assert severity_for(unverified) is Severity.NEEDS_REVIEW
    assert severity_for(verified, unverified) is Severity.NEEDS_REVIEW


def test_finding_cites_the_first_entry(zz_config: JurisdictionConfig) -> None:
    resolved = resolve(zz_config, AFTER_AMENDMENT)
    assert build_finding(resolved.breaks, resolved.daily_rest, **DETAILS) == Finding(
        severity=Severity.NEEDS_REVIEW, citation="Invented Act", **DETAILS
    )
