from collections.abc import Collection, Sequence
from datetime import date, timedelta
from functools import partial

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shiftproof.config.resolve import ResolvedConfig, resolve
from shiftproof.config.schema import (
    JurisdictionConfig,
    ParameterStatus,
    RestOption,
    WeeklyRestParams,
)
from shiftproof.model import Employee, Finding, Jurisdiction, Period, Severity, Shift
from shiftproof.rules.weekly_rest import WeeklyRest
from tests import builders
from tests.builders import (
    ADULT,
    AGED_16,
    AGED_17,
    CHILD,
    GB,
    TURNS_16_ON_3_NOV,
    TURNS_18_ON_2_NOV,
    TURNS_18_ON_3_NOV,
    WORKERS,
    Span,
    gb_with_status,
    local,
    worked,
    worker,
)

check = partial(builders.check, WeeklyRest())

VIOLATION, NEEDS_REVIEW = Severity.VIOLATION, Severity.NEEDS_REVIEW
Outcome = tuple[str, Severity, str]


def nine_to_five(day: date) -> Span:
    return f"{day}T09:00", f"{day}T17:00"


def every_day(first: str, last: str, off: Collection[str] = ()) -> tuple[Shift, ...]:
    start, end = date.fromisoformat(first), date.fromisoformat(last)
    days = [start + timedelta(days=n) for n in range((end - start).days + 1)]
    spans = [nine_to_five(day) for day in days if day.isoformat() not in off]
    return worked(*spans)


def period(first: str, last: str) -> Period:
    return Period(start=date.fromisoformat(first), end=date.fromisoformat(last))


def outcome(monday: str, severity: Severity, rest: str, required: str) -> Outcome:
    text = f"longest rest in the week of {monday} is {rest}, {required} required"
    return monday, severity, text


def outcomes(findings: Sequence[Finding]) -> list[Outcome]:
    return [
        (finding.business_date.isoformat(), finding.severity, finding.message)
        for finding in findings
    ]


# The days on either side of the week are enough to show a breach in it.
ONE_WEEK = ("2026-11-08", "2026-11-16")
# With fortnightly rest, 48 hours in either neighbouring week will do instead, so the
# rota has to cover all three.
THREE_WEEKS = ("2026-11-01", "2026-11-23")
FORTNIGHTLY = worker(fortnightly_rest=True)


def resting_from_wednesday(
    rota: Span, until: str, off: Collection[str] = ()
) -> tuple[Shift, ...]:
    """The rest starts at 17:00 on 11 November."""
    first, last = rota
    back = worked((until, "2026-11-13T20:00"))
    return every_day(first, "2026-11-11", off) + back + every_day("2026-11-14", last)


def test_week_without_a_long_rest_is_one_cited_finding() -> None:
    (finding,) = check([worker()], every_day(*ONE_WEEK))
    assert finding == Finding(
        rule_id="weekly_rest",
        severity=VIOLATION,
        employee_id="e1",
        business_date=date(2026, 11, 9),
        span_start=local("2026-11-09T00:00"),
        span_end=local("2026-11-16T00:00"),
        message="longest rest in the week of 2026-11-09 is 16h00m, 24h required",
        citation="Working Time Regulations 1998, reg. 11",
    )


@pytest.mark.parametrize(
    ("born", "until", "expected"),
    [
        pytest.param(
            ADULT,
            "2026-11-12T16:59",
            [(VIOLATION, "23h59m", "24h")],
            id="adult 23h59",
        ),
        pytest.param(
            ADULT,
            "2026-11-12T17:00",
            [(NEEDS_REVIEW, "24h00m", "35h")],
            id="adult 24h",
        ),
        pytest.param(
            ADULT,
            "2026-11-13T03:59",
            [(NEEDS_REVIEW, "34h59m", "35h")],
            id="adult 34h59",
        ),
        pytest.param(ADULT, "2026-11-13T04:00", [], id="adult 35h"),
        pytest.param(
            AGED_17,
            "2026-11-13T16:59",
            [(VIOLATION, "47h59m", "48h")],
            id="young 47h59",
        ),
        pytest.param(AGED_17, "2026-11-13T17:00", [], id="young 48h"),
    ],
)
def test_length_of_the_rest_decides_the_severity(
    born: date, until: str, expected: list[tuple[Severity, str, str]]
) -> None:
    findings = check([worker(born)], resting_from_wednesday(ONE_WEEK, until))
    assert outcomes(findings) == [outcome("2026-11-09", *each) for each in expected]


@pytest.mark.parametrize(
    ("born", "config", "severity"),
    [
        pytest.param(ADULT, GB, VIOLATION, id="adult"),
        pytest.param(
            ADULT,
            gb_with_status("weekly_rest", ParameterStatus.UNVERIFIED),
            NEEDS_REVIEW,
            id="adult, weekly rest unverified",
        ),
        pytest.param(
            ADULT,
            gb_with_status("daily_rest", ParameterStatus.UNVERIFIED),
            VIOLATION,
            id="adult, daily rest unverified but not added",
        ),
        pytest.param(
            ADULT,
            gb_with_status("young_worker_under_age", ParameterStatus.UNVERIFIED),
            VIOLATION,
            id="adult, upper bound unverified",
        ),
        pytest.param(AGED_17, GB, VIOLATION, id="17"),
        pytest.param(
            AGED_17,
            gb_with_status("young_worker_under_age", ParameterStatus.UNVERIFIED),
            NEEDS_REVIEW,
            id="17, upper bound unverified",
        ),
        pytest.param(AGED_16, GB, NEEDS_REVIEW, id="16"),
    ],
)
def test_every_entry_used_affects_severity_but_only_weekly_rest_is_cited(
    born: date, config: ResolvedConfig, severity: Severity
) -> None:
    findings = check([worker(born)], every_day(*THREE_WEEKS), config)
    middle = next(each for each in findings if each.business_date.day == 9)
    assert middle.severity is severity
    assert middle.citation == GB.weekly_rest.cited_for_young().source.citation


@pytest.mark.parametrize(
    ("start", "monday"),
    [
        pytest.param("2026-11-08T23:59", "2026-11-02", id="23:59 on Sunday"),
        pytest.param("2026-11-09T00:00", "2026-11-09", id="00:00 on Monday"),
    ],
)
def test_shift_belongs_to_the_week_it_starts_in(start: str, monday: str) -> None:
    # No week has 200 hours to show, so every week with a shift gets a finding.
    option = RestOption(rest_periods=1, rest_hours=200, period_days=7)
    impossible = WeeklyRestParams(adult=(option,), young=(option,))
    entry = GB.weekly_rest.model_copy(update={"parameters": impossible})
    config = GB.model_copy(update={"weekly_rest": entry})
    (finding,) = check([worker()], worked((start, "2026-11-09T07:00")), config)
    assert finding.business_date.isoformat() == monday


@pytest.mark.parametrize(
    ("first_start", "severity"),
    [
        pytest.param("2026-11-08T23:59", VIOLATION, id="ends on Sunday"),
        pytest.param("2026-11-09T00:00", VIOLATION, id="ends as the week starts"),
        pytest.param("2026-11-09T00:01", NEEDS_REVIEW, id="a minute into the week"),
    ],
)
def test_rest_counts_for_a_week_it_shares_time_with(
    first_start: str, severity: Severity
) -> None:
    first = worked((first_start, "2026-11-09T08:00"))
    findings = check([worker(AGED_17)], first + every_day("2026-11-10", "2026-11-16"))
    assert outcomes(findings) == [outcome("2026-11-09", severity, "25h00m", "48h")]


@pytest.mark.parametrize(
    ("off", "expected"),
    [
        pytest.param(
            ["2026-11-08"],
            [
                outcome("2026-11-02", VIOLATION, "40h00m", "48h"),
                outcome("2026-11-09", VIOLATION, "40h00m", "48h"),
            ],
            id="off Sunday",
        ),
        pytest.param(["2026-11-08", "2026-11-09"], [], id="off Sunday and Monday"),
    ],
)
def test_rest_across_the_week_boundary_counts_in_full_for_both_weeks(
    off: list[str], expected: list[Outcome]
) -> None:
    shifts = every_day("2026-11-01", "2026-11-16", off)
    assert outcomes(check([worker(AGED_17)], shifts)) == expected


@pytest.mark.parametrize(
    ("until", "expected"),
    [
        pytest.param(
            "2026-03-30T12:00",
            [outcome("2026-03-23", VIOLATION, "47h00m", "48h")],
            id="48h by the clock is 47h",
        ),
        pytest.param("2026-03-30T13:00", [], id="49h by the clock is 48h"),
    ],
)
def test_rest_over_a_clock_change_is_real_hours(
    until: str, expected: list[Outcome]
) -> None:
    before = every_day("2026-03-22", "2026-03-27")
    around = worked(
        ("2026-03-28T09:00", "2026-03-28T12:00"), (until, "2026-03-30T20:00")
    )
    # Still 17 in March 2026.
    findings = check([worker(TURNS_18_ON_2_NOV)], before + around)
    assert outcomes(findings) == expected
    for finding in findings:
        assert finding.span_end - finding.span_start == timedelta(hours=167)


@pytest.mark.parametrize(
    ("off", "expected"),
    [
        pytest.param(["2026-11-04", "2026-11-05"], [], id="64h the week before"),
        pytest.param(["2026-11-18", "2026-11-19"], [], id="64h the week after"),
        pytest.param(["2026-11-04", "2026-11-06"], [], id="40h twice the week before"),
        pytest.param(
            ["2026-11-04"],
            [outcome("2026-11-09", VIOLATION, "16h00m", "24h")],
            id="40h once is not two rests",
        ),
        pytest.param(
            ["2026-11-04", "2026-11-18"],
            [outcome("2026-11-09", VIOLATION, "16h00m", "24h")],
            id="40h before and 40h after share no block",
        ),
    ],
)
def test_fortnight_options_use_either_neighbouring_week(
    off: list[str], expected: list[Outcome]
) -> None:
    assert outcomes(check([FORTNIGHTLY], every_day(*THREE_WEEKS, off))) == expected


@pytest.mark.parametrize(
    ("employee", "required"),
    [
        pytest.param(worker(), "24h", id="adult without the flag"),
        pytest.param(worker(AGED_17, fortnightly_rest=True), "48h", id="17 with it"),
    ],
)
def test_only_an_adult_with_the_flag_has_the_fortnight_options(
    employee: Employee, required: str
) -> None:
    two_days_off = every_day(*THREE_WEEKS, ["2026-11-04", "2026-11-05"])
    middle = outcome("2026-11-09", VIOLATION, "16h00m", required)
    assert middle in outcomes(check([employee], two_days_off))


def test_daily_rest_is_added_to_the_fortnight_options_too() -> None:
    before = every_day("2026-11-01", "2026-11-03")
    after_48_hours = worked(("2026-11-05T17:00", "2026-11-05T20:00"))
    shifts = before + after_48_hours + every_day("2026-11-06", "2026-11-23")
    assert outcomes(check([FORTNIGHTLY], shifts)) == [
        outcome("2026-11-09", NEEDS_REVIEW, "16h00m", "35h")
    ]


@pytest.mark.parametrize(
    ("born", "last", "expected"),
    [
        pytest.param(ADULT, "2026-11-02", [], id="one shift"),
        pytest.param(ADULT, "2026-11-06", [], id="adult Monday to Friday"),
        pytest.param(ADULT, "2026-11-07", [], id="adult Monday to Saturday"),
        pytest.param(
            ADULT,
            "2026-11-08",
            [outcome("2026-11-02", NEEDS_REVIEW, "16h00m", "24h")],
            id="adult seven days in a row",
        ),
        pytest.param(AGED_17, "2026-11-06", [], id="young Monday to Friday"),
        pytest.param(
            AGED_17,
            "2026-11-07",
            [outcome("2026-11-02", NEEDS_REVIEW, "31h00m", "48h")],
            id="young Monday to Saturday",
        ),
    ],
)
def test_rota_of_one_week_is_judged_on_the_time_it_shows(
    born: date, last: str, expected: list[Outcome]
) -> None:
    shifts = every_day("2026-11-02", last)
    assert outcomes(check([worker(born)], shifts)) == expected


@pytest.mark.parametrize("colleague_works_on", ["2026-10-30", "2026-11-13"])
def test_weeks_with_only_a_colleagues_shifts_are_shown_as_free(
    colleague_works_on: str,
) -> None:
    colleague = nine_to_five(date.fromisoformat(colleague_works_on))
    shifts = every_day("2026-11-02", "2026-11-08") + worked(colleague, employee_id="e2")
    assert check([worker(), worker(employee_id="e2")], shifts) == []


@pytest.mark.parametrize(
    ("declared", "severity"),
    [
        pytest.param(period("2026-11-02", "2026-11-08"), VIOLATION, id="its week"),
        pytest.param(None, NEEDS_REVIEW, id="no period"),
    ],
)
def test_seven_days_in_a_row_break_the_law_in_a_declared_week(
    declared: Period | None, severity: Severity
) -> None:
    shifts = every_day("2026-11-02", "2026-11-08")
    findings = check([worker()], shifts, period=declared)
    assert outcomes(findings) == [outcome("2026-11-02", severity, "16h00m", "24h")]


@pytest.mark.parametrize(
    ("saturday_ends", "expected"),
    [
        pytest.param("17:00", [(NEEDS_REVIEW, "31h00m", "35h")], id="31h"),
        pytest.param("13:01", [(NEEDS_REVIEW, "34h59m", "35h")], id="34h59"),
        pytest.param("13:00", [], id="35h"),
    ],
)
def test_adult_off_on_the_last_day_of_the_period(
    saturday_ends: str, expected: list[tuple[Severity, str, str]]
) -> None:
    saturday = worked(("2026-11-07T09:00", f"2026-11-07T{saturday_ends}"))
    shifts = every_day("2026-11-02", "2026-11-06") + saturday
    findings = check([worker()], shifts, period=period("2026-11-02", "2026-11-08"))
    assert outcomes(findings) == [outcome("2026-11-02", *each) for each in expected]


@pytest.mark.parametrize(
    ("first", "last", "severities"),
    [
        pytest.param(
            "2026-11-03", "2026-11-15", [NEEDS_REVIEW, VIOLATION], id="at the start"
        ),
        pytest.param(
            "2026-11-02", "2026-11-14", [VIOLATION, NEEDS_REVIEW], id="at the end"
        ),
        pytest.param("2026-11-03", "2026-11-07", [NEEDS_REVIEW], id="at both ends"),
    ],
)
def test_week_that_sticks_out_of_the_period_needs_review(
    first: str, last: str, severities: list[Severity]
) -> None:
    findings = check([worker()], every_day(first, last), period=period(first, last))
    assert [finding.severity for finding in findings] == severities


def test_rest_over_sunday_midnight_inside_the_period_counts_for_both_weeks() -> None:
    shifts = every_day("2026-11-02", "2026-11-15", ["2026-11-08", "2026-11-09"])
    declared = period("2026-11-02", "2026-11-15")
    assert check([worker(AGED_17)], shifts, period=declared) == []


@pytest.mark.parametrize(
    ("first", "last", "off", "rest"),
    [
        pytest.param("2026-11-09", "2026-11-15", "2026-11-09", "33h00m", id="start"),
        pytest.param("2026-11-02", "2026-11-08", "2026-11-08", "31h00m", id="end"),
    ],
)
def test_rest_is_cut_at_the_edge_of_the_period(
    first: str, last: str, off: str, rest: str
) -> None:
    shifts = every_day(first, last, [off])
    findings = check([worker(AGED_17)], shifts, period=period(first, last))
    assert outcomes(findings) == [outcome(first, VIOLATION, rest, "48h")]


@pytest.mark.parametrize(
    ("employee", "expected"),
    [
        pytest.param(FORTNIGHTLY, [], id="fortnightly rest"),
        pytest.param(
            worker(),
            [outcome("2026-11-02", VIOLATION, "16h00m", "24h")],
            id="weekly rest",
        ),
    ],
)
def test_week_off_after_seven_days_needs_the_flag(
    employee: Employee, expected: list[Outcome]
) -> None:
    # The last shift ends at Sunday midnight, so the rest is in the second week only.
    days = [date(2026, 11, day) for day in range(2, 9)]
    evenings = [(f"{day}T16:00", f"{day + timedelta(days=1)}T00:00") for day in days]
    declared = period("2026-11-02", "2026-11-15")
    assert outcomes(check([employee], worked(*evenings), period=declared)) == expected


@pytest.mark.parametrize(
    ("last", "severities"),
    [
        pytest.param("2026-11-08", [NEEDS_REVIEW], id="one week"),
        pytest.param("2026-11-15", [NEEDS_REVIEW] * 2, id="two weeks"),
        pytest.param(
            "2026-11-22", [NEEDS_REVIEW, VIOLATION, NEEDS_REVIEW], id="three weeks"
        ),
    ],
)
def test_fortnight_that_may_reach_outside_the_period_needs_review(
    last: str, severities: list[Severity]
) -> None:
    first = "2026-11-02"
    findings = check([FORTNIGHTLY], every_day(first, last), period=period(first, last))
    assert [finding.severity for finding in findings] == severities


def test_young_workers_flag_does_not_open_a_declared_week() -> None:
    first, last = "2026-11-02", "2026-11-08"
    young = worker(AGED_17, fortnightly_rest=True)
    findings = check([young], every_day(first, last), period=period(first, last))
    assert outcomes(findings) == [outcome(first, VIOLATION, "16h00m", "48h")]


@pytest.mark.parametrize(
    "employee",
    [
        pytest.param(worker(jurisdiction=Jurisdiction.IE), id="other jurisdiction"),
        pytest.param(worker(CHILD), id="child"),
    ],
)
def test_employee_out_of_scope_is_skipped(employee: Employee) -> None:
    assert check([employee], every_day(*THREE_WEEKS)) == []


def test_rota_without_shifts_has_no_findings() -> None:
    assert check([worker()], []) == []


@pytest.mark.parametrize(
    ("born", "off", "expected"),
    [
        pytest.param(TURNS_18_ON_2_NOV, "2026-11-04", [], id="18 on the first shift"),
        pytest.param(
            TURNS_18_ON_3_NOV,
            "2026-11-04",
            [outcome("2026-11-02", VIOLATION, "40h00m", "48h")],
            id="18 a day after the first shift",
        ),
        pytest.param(
            TURNS_18_ON_3_NOV, "2026-11-02", [], id="18 on Tuesday, off on Monday"
        ),
        pytest.param(
            TURNS_16_ON_3_NOV, "2026-11-04", [], id="child on the first shift"
        ),
    ],
)
def test_age_is_taken_on_the_first_shift_of_the_week(
    born: date, off: str, expected: list[Outcome]
) -> None:
    shifts = every_day("2026-11-01", "2026-11-09", [off])
    assert outcomes(check([worker(born)], shifts)) == expected


@pytest.mark.parametrize(
    ("off", "until", "expected"),
    [
        pytest.param(
            [],
            "2026-11-12T12:59",
            [outcome("2026-11-09", VIOLATION, "19h59m", "20h")],
            id="under the weekly rest",
        ),
        pytest.param(
            [],
            "2026-11-12T19:59",
            [outcome("2026-11-09", NEEDS_REVIEW, "26h59m", "27h")],
            id="under weekly and daily rest together",
        ),
        pytest.param([], "2026-11-12T20:00", [], id="weekly and daily rest"),
        pytest.param(
            ["2026-11-04", "2026-11-05"],
            "2026-11-12T10:59",
            [outcome("2026-11-09", VIOLATION, "17h59m", "20h")],
            id="64h once the week before is one rest",
        ),
        pytest.param(
            ["2026-11-04", "2026-11-06"],
            "2026-11-12T10:59",
            [],
            id="40h twice the week before",
        ),
    ],
)
def test_figures_come_from_the_configuration(
    zz_config: JurisdictionConfig,
    off: list[str],
    until: str,
    expected: list[Outcome],
) -> None:
    # An employee can only belong to a known jurisdiction, so ZZ's figures borrow GB.
    zz = resolve(zz_config, date(2026, 1, 1)).model_copy(update={"jurisdiction": "GB"})
    shifts = resting_from_wednesday(THREE_WEEKS, until, off)
    findings = outcomes(check([FORTNIGHTLY], shifts, zz))
    # The outer weeks have findings too. ZZ asks for two rests in a fortnight, and the
    # open time at each end of the rota is one.
    assert [each for each in findings if each[0] == "2026-11-09"] == expected


EVERYONE = (*WORKERS, worker(employee_id="e4", fortnightly_rest=True))


@st.composite
def four_busy_weeks(draw: st.DrawFn) -> list[Shift]:
    shifts: list[Shift] = []
    for employee in EVERYONE:
        off = draw(st.sets(st.integers(0, 27), max_size=4))
        for number in set(range(28)) - off:
            day = date(2026, 11, 1) + timedelta(days=number)
            start = draw(st.integers(6, 14))
            span = (f"{day}T{start:02}:00", f"{day}T{start + 8}:00")
            shifts += worked(span, employee_id=employee.id)
    return shifts


def places(findings: Sequence[Finding]) -> set[tuple[str, date]]:
    return {(finding.employee_id, finding.business_date) for finding in findings}


def violations(shifts: Sequence[Shift]) -> set[tuple[str, date]]:
    findings = check(EVERYONE, shifts)
    return places([each for each in findings if each.severity is VIOLATION])


@given(shifts=four_busy_weeks(), data=st.data())
def test_removing_a_shift_never_adds_a_violation(
    shifts: list[Shift], data: st.DataObject
) -> None:
    # A NEEDS_REVIEW can appear, because the rota may then cover fewer weeks.
    index = data.draw(st.integers(0, len(shifts) - 1))
    assert violations(shifts[:index] + shifts[index + 1 :]) <= violations(shifts)


@given(
    shifts=four_busy_weeks(),
    start=st.dates(date(2026, 10, 25), date(2026, 11, 1)),
    end=st.dates(date(2026, 11, 28), date(2026, 12, 6)),
    data=st.data(),
)
def test_removing_a_shift_from_a_declared_period_never_adds_a_finding(
    shifts: list[Shift], start: date, end: date, data: st.DataObject
) -> None:
    index = data.draw(st.integers(0, len(shifts) - 1))
    fewer = shifts[:index] + shifts[index + 1 :]
    declared = Period(start=start, end=end)
    before = places(check(EVERYONE, shifts, period=declared))
    assert places(check(EVERYONE, fewer, period=declared)) <= before


@given(shifts=four_busy_weeks())
def test_reversing_the_input_does_not_change_the_findings(shifts: list[Shift]) -> None:
    forwards = sorted(check(EVERYONE, shifts), key=Finding.sort_key)
    backwards = sorted(check(EVERYONE[::-1], shifts[::-1]), key=Finding.sort_key)
    assert forwards == backwards
