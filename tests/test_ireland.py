"""What the two Irish Acts ask for and Great Britain's Regulations do not."""

from datetime import date

import pytest

from shiftproof.checker import check_rota
from shiftproof.model import Jurisdiction, Rota
from tests.builders import ADULT, AGED_16, AGED_17, Span, worked, worker

ACT_1996 = "Protection of Young Persons (Employment) Act 1996"
ACT_1997 = "Organisation of Working Time Act 1997"


def outcomes(born: date, *spans: Span, unpaid: int = 0) -> list[str]:
    rota = Rota(
        id="r1",
        employees=(worker(born, Jurisdiction.IE),),
        shifts=worked(*spans, unpaid=unpaid),
    )
    findings = check_rota(rota).findings
    return [f"{each.severity} {each.rule_id} {each.citation}" for each in findings]


def on_monday(span: Span) -> Span:
    start, end = span
    return f"2026-11-02T{start}", f"2026-11-02T{end}"


SHORT = f"VIOLATION breaks {ACT_1997}, s. 12"
DOUBTFUL = f"NEEDS_REVIEW breaks {ACT_1997}, s. 12"
YOUNG = f"VIOLATION breaks {ACT_1996}, s. 6(1)(e)"
IN_THREE_PARTS = [("09:00", "11:30"), ("11:45", "13:45"), ("14:00", "16:30")]
CLOSE_THEN_OPEN = (
    ("2026-11-02T15:00", "2026-11-02T22:00"),
    ("2026-11-03T07:00", "2026-11-03T14:00"),
)


@pytest.mark.parametrize(
    ("born", "citation"),
    [
        pytest.param(ADULT, f"{ACT_1997}, s. 11", id="adult"),
        pytest.param(AGED_17, f"{ACT_1996}, s. 6(1)(c)", id="17"),
        pytest.param(AGED_16, f"{ACT_1996}, s. 6(1)(c)", id="16"),
    ],
)
def test_a_finding_cites_the_act_for_the_age(born: date, citation: str) -> None:
    findings = outcomes(born, *CLOSE_THEN_OPEN, unpaid=30)
    assert findings == [f"VIOLATION daily_rest {citation}"]


@pytest.mark.parametrize(
    ("born", "spans", "unpaid", "found"),
    [
        pytest.param(ADULT, [("09:00", "13:30")], 0, [], id="adult, 4h30"),
        pytest.param(ADULT, [("09:00", "13:31")], 0, [SHORT], id="adult, 4h31"),
        pytest.param(ADULT, [("09:00", "13:46")], 14, [SHORT], id="adult, 14 of 15"),
        pytest.param(ADULT, [("09:00", "13:46")], 15, [], id="adult, 15 of 15"),
        pytest.param(ADULT, [("09:00", "15:15")], 15, [], id="adult, 6h"),
        pytest.param(ADULT, [("09:00", "15:16")], 15, [SHORT], id="adult, 6h01"),
        pytest.param(ADULT, [("09:00", "15:31")], 30, [], id="adult, 30 of 30"),
        pytest.param(ADULT, IN_THREE_PARTS, 0, [DOUBTFUL], id="adult, 15 and 15"),
        pytest.param(AGED_17, [("09:00", "13:30")], 0, [], id="17, 4h30"),
        pytest.param(AGED_17, [("09:00", "14:00")], 29, [YOUNG], id="17, 29 of 30"),
        pytest.param(AGED_17, [("09:00", "14:01")], 30, [], id="17, 30 of 30"),
        pytest.param(AGED_17, IN_THREE_PARTS, 0, [YOUNG], id="17, 15 and 15"),
    ],
)
def test_breaks(born: date, spans: list[Span], unpaid: int, found: list[str]) -> None:
    assert outcomes(born, *map(on_monday, spans), unpaid=unpaid) == found
