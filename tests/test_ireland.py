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
