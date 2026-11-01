from datetime import date, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from shiftproof import model
from shiftproof.model import (
    Finding,
    JurisdictionConfig,
    Rota,
    Severity,
    register_rule,
    registered_rules,
)

BASE = Finding(
    rule_id="rule-b",
    severity=Severity.VIOLATION,
    employee_id="e2",
    business_date=date(2026, 3, 3),
    span_start=datetime.fromisoformat("2026-03-03T09:00Z"),
    span_end=datetime.fromisoformat("2026-03-03T17:00Z"),
    message="message b",
    citation="citation b",
)

OTHER_VALUES: dict[str, object] = {
    "rule_id": "rule-a",
    "severity": Severity.NEEDS_REVIEW,
    "employee_id": "e1",
    "business_date": date(2026, 3, 2),
    "span_start": datetime.fromisoformat("2026-03-03T08:00Z"),
    "span_end": datetime.fromisoformat("2026-03-03T18:00Z"),
    "message": "message a",
    "citation": "citation a",
}


def variant(**changes: object) -> Finding:
    return BASE.model_copy(update=changes)


# Same instant as BASE, written with another offset: equal, but serialises differently.
SHIFTED_OFFSET = variant(span_start=datetime.fromisoformat("2026-03-03T10:00+01:00"))

FINDINGS = [
    BASE,
    SHIFTED_OFFSET,
    *(variant(**{name: value}) for name, value in OTHER_VALUES.items()),
]


def serialised_in_order(findings: list[Finding]) -> list[str]:
    return [item.model_dump_json() for item in sorted(findings, key=Finding.sort_key)]


def test_sort_determinism_covers_every_field() -> None:
    assert set(OTHER_VALUES) == set(Finding.model_fields)


@given(shuffled=st.permutations(FINDINGS))
def test_sort_order_ignores_input_order(shuffled: list[Finding]) -> None:
    assert serialised_in_order(shuffled) == serialised_in_order(FINDINGS)


def test_findings_sort_by_day_then_employee_then_rule() -> None:
    next_day = variant(
        business_date=date(2026, 3, 4), employee_id="e1", rule_id="rule-a"
    )
    first_employee = variant(employee_id="e1")
    first_rule = variant(rule_id="rule-a")
    ordered = sorted([next_day, BASE, first_rule, first_employee], key=Finding.sort_key)
    assert ordered == [first_employee, first_rule, BASE, next_day]


def test_finding_is_immutable() -> None:
    with pytest.raises(ValidationError, match="frozen"):
        BASE.message = "edited"  # type: ignore[misc]  # the write is under test


@pytest.fixture
def empty_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(model, "_registry", [])


@pytest.mark.usefixtures("empty_registry")
def test_register_rule_adds_a_usable_instance() -> None:
    @register_rule
    class NeverFinds:
        def check(
            self, rota: Rota, jurisdiction_config: JurisdictionConfig
        ) -> list[Finding]:
            return []

    (rule,) = registered_rules()
    assert isinstance(rule, NeverFinds)
    assert rule.check(Rota(id="r1", employees=(), shifts=()), {}) == []
