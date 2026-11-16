"""What the two Irish Acts ask for and Great Britain's Regulations do not."""

from datetime import date

import pytest

from shiftproof.checker import check_rota
from shiftproof.model import (
    Employee,
    Finding,
    Jurisdiction,
    Period,
    Rota,
    Severity,
    Shift,
)
from tests.builders import ADULT, AGED_16, AGED_17, TWO_WEEKS, Span, worked, worker

ACT_1996 = "Protection of Young Persons (Employment) Act 1996"
ACT_1997 = "Organisation of Working Time Act 1997"


ONE_WEEK = Period(start=date(2026, 11, 2), end=date(2026, 11, 8))


def judge(
    employee: Employee, shifts: tuple[Shift, ...], period: Period | None = None
) -> tuple[Finding, ...]:
    rota = Rota(id="r1", period=period, employees=(employee,), shifts=shifts)
    return check_rota(rota).findings


def cited(findings: tuple[Finding, ...]) -> list[str]:
    return [f"{each.severity} {each.rule_id} {each.citation}" for each in findings]


def outcomes(born: date, *spans: Span, unpaid: int = 0) -> list[str]:
    employee = worker(born, Jurisdiction.IE)
    return cited(judge(employee, worked(*spans, unpaid=unpaid)))


def day_in_november(day: int) -> Span:
    return f"2026-11-{day:02}T09:00", f"2026-11-{day:02}T15:00"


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


@pytest.mark.parametrize(
    ("born", "spans", "message"),
    [
        pytest.param(
            ADULT,
            [("09:00", "14:00"), ("18:00", "22:00")],
            "5h00m of working time in one stretch, longest break 0m, 15m required",
            id="long morning",
        ),
        pytest.param(
            ADULT,
            [("09:00", "13:00"), ("17:00", "19:30"), ("19:40", "21:50")],
            "4h40m of working time in one stretch, longest break 10m, 15m required",
            id="two shifts with a short gap",
        ),
        pytest.param(
            ADULT,
            [("06:00", "10:00"), ("10:20", "12:50"), ("17:00", "18:00")],
            "6h30m of working time in one stretch, longest break 20m, 30m required",
            id="a gap that ends the 4h30 and not the 6h",
        ),
        pytest.param(
            AGED_17,
            [("09:00", "13:45"), ("15:00", "18:00")],
            "4h45m of working time in one stretch, longest break 0m, 30m required",
            id="17",
        ),
    ],
)
def test_a_stretch_without_a_break_needs_review_in_a_day_that_has_one(
    born: date, spans: list[Span], message: str
) -> None:
    shifts = worked(*map(on_monday, spans))
    irish, british = worker(born, Jurisdiction.IE), worker(born)
    (finding,) = judge(irish, shifts)
    assert finding.severity is Severity.NEEDS_REVIEW
    assert finding.message == message
    assert judge(british, shifts) == ()


def test_a_finding_for_a_stretch_spans_that_stretch() -> None:
    shifts = worked(*map(on_monday, [("06:00", "08:00"), ("12:00", "17:00")]))
    (finding,) = judge(worker(jurisdiction=Jurisdiction.IE), shifts)
    assert (finding.span_start, finding.span_end) == (shifts[1].start, shifts[1].end)


def test_stretches_that_are_short_enough_pass() -> None:
    shifts = worked(*map(on_monday, [("08:00", "12:30"), ("12:45", "17:15")]))
    (finding,) = judge(worker(jurisdiction=Jurisdiction.IE), shifts)
    # Nine hours in the day still need 30 minutes, whatever the stretches are.
    assert finding.message.startswith("9h00m of working time, longest break 15m")
    late = worked(*map(on_monday, [("08:00", "12:30"), ("13:00", "17:30")]))
    assert judge(worker(jurisdiction=Jurisdiction.IE), late) == ()


DAYS_OFF = f"weekly_rest {ACT_1996}, s. 6(1)(d)"


@pytest.mark.parametrize(
    ("days", "found", "british"),
    [
        pytest.param((2, 3, 4, 5, 6), [], [], id="two days off in a row"),
        pytest.param(
            (2, 4, 5, 7, 8), [f"NEEDS_REVIEW {DAYS_OFF}"], ["VIOLATION"], id="two apart"
        ),
        pytest.param(
            (2, 3, 4, 5, 6, 7),
            [f"VIOLATION {DAYS_OFF}"],
            ["VIOLATION"],
            id="one day off",
        ),
    ],
)
def test_two_separate_days_off_need_review_for_a_young_worker(
    days: tuple[int, ...], found: list[str], british: list[str]
) -> None:
    shifts = worked(*(day_in_november(day) for day in days), unpaid=30)
    irish = judge(worker(AGED_17, Jurisdiction.IE), shifts, ONE_WEEK)
    assert cited(irish) == found
    assert [
        each.severity for each in judge(worker(AGED_17), shifts, ONE_WEEK)
    ] == british


def test_one_day_off_a_week_is_not_two() -> None:
    # Off on Sundays only, so each Monday morning still belongs to the rest before it.
    shifts = worked(*map(day_in_november, [2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14]))
    irish = judge(worker(AGED_17, Jurisdiction.IE), shifts, TWO_WEEKS)
    assert {each.severity for each in irish} == {Severity.VIOLATION}
