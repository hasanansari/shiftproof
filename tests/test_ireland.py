"""What the two Irish Acts ask for and Great Britain's Regulations do not."""

import re
from collections.abc import Iterable
from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shiftproof.cases.generate import generate_rota
from shiftproof.cases.spec import RotaSpec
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
from shiftproof.weeks import MONDAY
from tests.builders import ADULT, AGED_16, AGED_17, TWO_WEEKS, Span, worked, worker

ACT_1996 = "Protection of Young Persons (Employment) Act 1996"
ACT_1997 = "Organisation of Working Time Act 1997"


ONE_WEEK = Period(start=date(2026, 11, 2), end=date(2026, 11, 8))
SIX_DAYS = Period(start=date(2026, 11, 2), end=date(2026, 11, 7))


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


# Until 5 July 2002 a child was someone under 16 or under the school-leaving age,
# whichever was higher. So 15 was too young for certain, and 16 has to be reviewed.
@pytest.mark.parametrize(
    ("born", "found"),
    [
        pytest.param(date(1985, 12, 1), [], id="15"),
        pytest.param(
            date(1985, 6, 1),
            [f"NEEDS_REVIEW daily_rest {ACT_1996}, s. 6(1)(c)"],
            id="16",
        ),
    ],
)
def test_who_was_a_child_before_the_act_gave_one_age(
    born: date, found: list[str]
) -> None:
    close = ("2001-11-05T15:00", "2001-11-05T22:00")
    then_open = ("2001-11-06T07:00", "2001-11-06T14:00")
    assert outcomes(born, close, then_open, unpaid=30) == found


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
            ADULT,
            [("06:00", "07:00"), ("07:15", "12:15"), ("16:15", "17:15")],
            "5h00m of working time in one stretch, longest break 0m, 15m required",
            id="a gap of exactly the break ends a stretch",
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
    ("off", "found"),
    [
        pytest.param({7, 8, 14, 15}, [], id="two days off in a row"),
        pytest.param({3, 6, 10, 13}, [f"NEEDS_REVIEW {DAYS_OFF}"], id="two apart"),
        pytest.param({8, 15}, [f"VIOLATION {DAYS_OFF}"], id="one day off"),
    ],
)
def test_two_separate_days_off_need_review_for_a_young_worker(
    off: set[int], found: list[str]
) -> None:
    days = [day_in_november(day) for day in range(2, 16) if day not in off]
    irish = judge(worker(AGED_17, Jurisdiction.IE), worked(*days, unpaid=30), TWO_WEEKS)
    assert cited(irish) == found


def on_days(days: Iterable[int], start: str, end: str) -> list[Span]:
    return [(f"2026-11-{day:02}T{start}", f"2026-11-{day:02}T{end}") for day in days]


@pytest.mark.parametrize(
    ("late_start", "found"),
    [
        pytest.param("13:00", f"NEEDS_REVIEW {DAYS_OFF}", id="24h"),
        pytest.param("12:59", f"VIOLATION {DAYS_OFF}", id="23h59"),
    ],
)
def test_a_separate_day_off_of_a_young_worker_is_24_hours(
    late_start: str, found: str
) -> None:
    """Early and late shifts in turn leave one long rest in every two days (A28)."""
    early = on_days(range(2, 16, 2), "07:00", "13:00")
    late = on_days(range(3, 16, 2), late_start, "19:00")
    shifts = worked(*early, *late, unpaid=30)
    assert cited(judge(worker(AGED_17, Jurisdiction.IE), shifts, TWO_WEEKS)) == [found]


def in_a_row(first: int, last: int) -> tuple[Shift, ...]:
    return worked(*map(day_in_november, range(first, last + 1)), unpaid=30)


NOVEMBER = Period(start=date(2026, 11, 2), end=date(2026, 11, 29))


@pytest.mark.parametrize(
    ("first", "last", "period", "found"),
    [
        pytest.param(2, 8, ONE_WEEK, ["NEEDS_REVIEW"], id="all of one week"),
        pytest.param(2, 7, SIX_DAYS, ["NEEDS_REVIEW"], id="all that the rota shows"),
        pytest.param(2, 15, TWO_WEEKS, ["VIOLATION"], id="all of two weeks"),
        pytest.param(2, 14, TWO_WEEKS, ["NEEDS_REVIEW"], id="all but the last day"),
        pytest.param(4, 11, NOVEMBER, [], id="8 in the middle"),
        pytest.param(4, 12, NOVEMBER, ["NEEDS_REVIEW"], id="9 in the middle"),
        pytest.param(4, 17, NOVEMBER, ["NEEDS_REVIEW"], id="14 in the middle"),
        pytest.param(4, 18, NOVEMBER, ["VIOLATION"], id="15 in the middle"),
        pytest.param(2, 6, None, [], id="five days without a period"),
        pytest.param(2, 8, None, ["NEEDS_REVIEW"], id="seven days without a period"),
    ],
)
def test_days_in_a_row(
    first: int, last: int, period: Period | None, found: list[str]
) -> None:
    findings = judge(
        worker(jurisdiction=Jurisdiction.IE), in_a_row(first, last), period
    )
    assert [each.severity for each in findings] == found


def test_a_run_of_short_weeks_is_one_finding() -> None:
    irish = worker(jurisdiction=Jurisdiction.IE)
    (finding,) = judge(irish, in_a_row(4, 18), NOVEMBER)
    # The rest that ends on the morning of the 4th still counts for that day.
    assert finding.business_date == date(2026, 11, 5)
    assert finding.span_start.isoformat() == "2026-11-05T00:00:00+00:00"
    assert finding.span_end.isoformat() == "2026-11-18T00:00:00+00:00"
    assert finding.message == (
        "longest rest in the 7 days from 2026-11-05 is 18h00m, 24h required"
    )


def test_a_run_names_a_week_that_falls_short_for_certain() -> None:
    # The first weeks have a rest of 34 hours, which is short only if the 11 are added.
    late = ("2026-11-08T15:00", "2026-11-08T23:00")
    shifts = in_a_row(2, 7) + worked(late, unpaid=30) + in_a_row(10, 20)
    (finding,) = judge(worker(jurisdiction=Jurisdiction.IE), shifts, NOVEMBER)
    assert finding.severity is Severity.NEEDS_REVIEW
    assert finding.message == (
        "longest rest in the 7 days from 2026-11-11 is 18h00m, 24h required"
    )
    assert finding.span_end.isoformat() == "2026-11-20T00:00:00+00:00"


MOSTLY_AT_WORK = st.sampled_from([True] * 11 + [False])


@given(between=st.lists(MOSTLY_AT_WORK, min_size=26, max_size=26))
def test_days_in_a_row_agree_with_counting_them(between: list[bool]) -> None:
    # Everybody works on the first and the last day. A day off there is cut short by the
    # edge of the period, and then the 11 hours on top can be missing (A19, A21).
    works = [True, *between, True]
    # Time off just before or after seven days counts for them (A17), so they fall short
    # only if the days on both sides are worked too. Outside the period nothing counts.
    days = "".join("x" if at_work else "-" for at_work in [True, *works, True])
    expected = {
        run.start() + 2: "VIOLATION" if len(run.group()) - 8 >= 7 else "NEEDS_REVIEW"
        for run in re.finditer("x{9,}", days)
    }
    shifts = worked(
        *(day_in_november(2 + day) for day, at_work in enumerate(works) if at_work),
        unpaid=30,
    )
    findings = judge(worker(jurisdiction=Jurisdiction.IE), shifts, NOVEMBER)
    assert {each.business_date.day: each.severity for each in findings} == expected


def test_one_day_off_a_week_is_not_two() -> None:
    # Off on Sundays only, so each Monday morning still belongs to the rest before it.
    shifts = worked(*map(day_in_november, [2, 3, 4, 5, 6, 7, 9, 10, 11, 12, 13, 14]))
    irish = judge(worker(AGED_17, Jurisdiction.IE), shifts, TWO_WEEKS)
    assert {each.severity for each in irish} == {Severity.VIOLATION}


def hours_findings(jurisdiction: Jurisdiction, hours: list[int]) -> list[Finding]:
    shifts = worked(
        *(
            (f"2026-11-{2 + day:02}T08:00", f"2026-11-{2 + day:02}T{8 + length:02}:00")
            for day, length in enumerate(hours)
            if length
        )
    )
    findings = judge(worker(AGED_17, jurisdiction), shifts, NOVEMBER)
    return [each for each in findings if each.rule_id == "young_hours"]


def test_forty_hours_apply_to_any_seven_days() -> None:
    # Wednesday to Sunday and then Monday to Friday, so 40 hours in each Monday week.
    hours = [0, 0, 8, 8, 8, 8, 8, 8, 8, 8, 8, 8]
    assert hours_findings(Jurisdiction.GB, hours) == []
    (finding,) = hours_findings(Jurisdiction.IE, hours)
    assert finding.severity is Severity.VIOLATION
    assert finding.citation == f"{ACT_1996}, s. 6(1)(a)"
    assert finding.message == (
        "56h00m of working time in the 7 days from 2026-11-04, 40h allowed"
    )


@given(hours=st.lists(st.integers(0, 8), min_size=28, max_size=28))
def test_weekly_hours_agree_with_adding_up_every_seven_days(hours: list[int]) -> None:
    padded = [0] * 6 + hours + [0] * 6
    totals = [sum(padded[start : start + 7]) for start in range(34)]
    over = [(start, total) for start, total in enumerate(totals) if total > 40]
    runs: list[list[tuple[int, int]]] = []
    for start, total in over:
        if runs and start - runs[-1][-1][0] < 7:
            runs[-1].append((start, total))
        else:
            runs.append([(start, total)])
    heaviest = [max(total for _, total in run) for run in runs]
    findings = hours_findings(Jurisdiction.IE, hours)
    assert [each.message.split("h")[0] for each in findings] == list(map(str, heaviest))


FOUR_WEEKS = [
    RotaSpec(
        seed=seed,
        employees=8,
        weeks=4,
        young_workers=4,
        first_monday=date(2026, 11, 2),
    )
    for seed in range(6)
]


def moved_to_ireland(rota: Rota) -> Rota:
    document = rota.model_dump()
    for employee in document["employees"]:
        employee["jurisdiction"] = Jurisdiction.IE
    return Rota.model_validate(document)


IRISH_BREAKS = [(0, 0), (4 * 60 + 30, 15), (6 * 60, 30)]


def days_with_too_short_a_break(rota: Rota) -> set[tuple[str, date]]:
    adults = {each.id for each in rota.employees if each.date_of_birth == ADULT}
    short = set()
    for shift in rota.shifts:
        unpaid = shift.unpaid_break_minutes
        worked_minutes = (shift.end - shift.start).total_seconds() / 60 - unpaid
        needed = max(minutes for over, minutes in IRISH_BREAKS if worked_minutes > over)
        if shift.employee_id in adults and unpaid < needed:
            short.add((shift.employee_id, rota.business_date(shift)))
    return short


def test_a_clean_british_rota_shows_only_what_the_two_laws_do_not_share() -> None:
    kinds = set()
    for british in map(generate_rota, FOUR_WEEKS):
        assert check_rota(british).findings == ()
        born = {each.id: each.date_of_birth for each in british.employees}
        findings = check_rota(moved_to_ireland(british)).findings
        for each in findings:
            who = "adult" if born[each.employee_id] == ADULT else "young"
            kinds.add((each.rule_id, each.severity.value, who))
        breaks = [each for each in findings if each.rule_id == "breaks"]
        assert {
            (each.employee_id, each.business_date) for each in breaks
        } == days_with_too_short_a_break(british)
        # Every Monday week is fine, so what is left comes from the other six starts.
        weeks = [each for each in findings if each.rule_id != "breaks"]
        assert all(each.business_date.weekday() != MONDAY for each in weeks)
    # Daily rest and the 8 hours a day are the same in both, so neither is here.
    assert kinds == {
        ("breaks", "VIOLATION", "adult"),
        ("weekly_rest", "NEEDS_REVIEW", "adult"),
        ("weekly_rest", "NEEDS_REVIEW", "young"),
        ("young_hours", "VIOLATION", "young"),
    }
