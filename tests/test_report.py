from datetime import date

import pytest

from shiftproof.checker import CheckResult
from shiftproof.model import Finding, Severity
from shiftproof.report import as_json, render_text
from shiftproof.report_lines import render_as_json
from tests.builders import local

FINDING = Finding(
    rule_id="breaks",
    severity=Severity.VIOLATION,
    employee_id="e1",
    business_date=date(2026, 11, 2),
    span_start=local("2026-11-02T09:00"),
    span_end=local("2026-11-02T16:30"),
    message="what was found",
    citation="Some Regulations, reg. 1",
)
VIOLATION = FINDING
REVIEW = FINDING.model_copy(update={"severity": Severity.NEEDS_REVIEW})


def text_of(*findings: Finding) -> str:
    result = CheckResult(rota_id="r1", as_of=date(2026, 11, 2), findings=findings)
    return render_text(result)


def test_a_finding_is_one_line() -> None:
    assert text_of(FINDING) == (
        "VIOLATION e1 2026-11-02 breaks: what was found [Some Regulations, reg. 1]\n"
        "1 violation, 0 need review\n"
    )


def test_a_report_and_a_key_are_json_in_the_same_layout() -> None:
    assert render_as_json(FINDING) == as_json(FINDING.model_dump(mode="json"))


def test_line_break_in_an_id_does_not_split_the_line() -> None:
    broken = FINDING.model_copy(update={"employee_id": "e\n1"})
    assert text_of(broken).startswith("VIOLATION e 1 2026-11-02 breaks: ")


@pytest.mark.parametrize(
    ("findings", "summary"),
    [
        pytest.param([], "no findings", id="none"),
        pytest.param([REVIEW], "0 violations, 1 needs review", id="one review"),
        pytest.param(
            [VIOLATION, REVIEW, VIOLATION, REVIEW],
            "2 violations, 2 need review",
            id="two of each",
        ),
    ],
)
def test_last_line_counts_each_severity(findings: list[Finding], summary: str) -> None:
    lines = text_of(*findings).splitlines()
    assert lines[-1] == summary
    assert len(lines) == len(findings) + 1
