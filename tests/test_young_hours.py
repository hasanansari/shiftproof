from collections.abc import Sequence
from datetime import date, timedelta
from functools import partial

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shiftproof.config.resolve import ResolvedConfig, resolve
from shiftproof.config.schema import JurisdictionConfig, ParameterStatus
from shiftproof.model import Finding, Jurisdiction, Period, Severity, Shift
from shiftproof.rules.young_hours import YoungHours
from tests import builders
from tests.builders import (
    ADULT,
    AGED_16,
    AGED_17,
    CHILD,
    GB,
    TURNS_16_ON_3_NOV,
    TURNS_17_ON_3_NOV,
    WORKERS,
    Span,
    gb_with_status,
    local,
    worked,
    worker,
)

check = partial(builders.check, YoungHours())

YOUNG = worker(AGED_17)
VIOLATION, NEEDS_REVIEW = Severity.VIOLATION, Severity.NEEDS_REVIEW
LONG_DAY = ("2026-11-02T09:00", "2026-11-02T18:00")


def days_of(hours: int, first: int, last: int) -> tuple[Shift, ...]:
    """One shift from 09:00 on each date in November 2026, without a break."""
    days = [date(2026, 11, day) for day in range(first, last + 1)]
    return worked(*[(f"{day}T09:00", f"{day}T{9 + hours}:00") for day in days])


def in_a_day(total: str, allowed: str = "8h") -> str:
    return f"{total} of working time in a day, {allowed} allowed"


def in_the_week(total: str, monday: str = "2026-11-02", allowed: str = "40h") -> str:
    return f"{total} of working time in the week of {monday}, {allowed} allowed"


def messages(findings: Sequence[Finding]) -> list[str]:
    in_order = sorted(findings, key=Finding.sort_key)
    return [finding.message for finding in in_order]


def test_long_day_is_one_cited_finding() -> None:
    (finding,) = check([YOUNG], worked(LONG_DAY))
    assert finding == Finding(
        rule_id="young_hours",
        severity=VIOLATION,
        employee_id="e1",
        business_date=date(2026, 11, 2),
        span_start=local("2026-11-02T09:00"),
        span_end=local("2026-11-02T18:00"),
        message=in_a_day("9h00m"),
        citation="Working Time Regulations 1998, reg. 5A",
    )


def test_long_week_is_one_cited_finding_dated_to_its_monday() -> None:
    (finding,) = check([YOUNG], days_of(7, 3, 8))
    assert finding == Finding(
        rule_id="young_hours",
        severity=VIOLATION,
        employee_id="e1",
        business_date=date(2026, 11, 2),
        span_start=local("2026-11-02T00:00"),
        span_end=local("2026-11-09T00:00"),
        message=in_the_week("42h00m"),
        citation="Working Time Regulations 1998, reg. 5A",
    )


@pytest.mark.parametrize(
    ("end", "unpaid", "expected"),
    [
        pytest.param("16:59", 0, [], id="7h59"),
        pytest.param("17:00", 0, [], id="8h00"),
        pytest.param("17:01", 0, [in_a_day("8h01m")], id="8h01"),
        pytest.param("18:00", 60, [], id="8h00 without the break"),
        pytest.param("18:00", 59, [in_a_day("8h01m")], id="8h01 without the break"),
    ],
)
def test_daily_limit(end: str, unpaid: int, expected: list[str]) -> None:
    shift = worked(("2026-11-02T09:00", f"2026-11-02T{end}"), unpaid=unpaid)
    assert messages(check([YOUNG], shift)) == expected


@pytest.mark.parametrize(
    ("saturday_ends", "expected"),
    [
        pytest.param("13:59", [], id="39h59"),
        pytest.param("14:00", [], id="40h00"),
        pytest.param("14:01", [in_the_week("40h01m")], id="40h01"),
    ],
)
def test_weekly_limit(saturday_ends: str, expected: list[str]) -> None:
    saturday = worked(("2026-11-07T09:00", f"2026-11-07T{saturday_ends}"))
    assert messages(check([YOUNG], days_of(7, 2, 6) + saturday)) == expected


def test_shifts_of_one_day_are_added_up() -> None:
    shifts = worked(
        ("2026-11-02T08:00", "2026-11-02T12:30"),
        ("2026-11-02T14:00", "2026-11-02T18:00"),
    )
    (finding,) = check([YOUNG], shifts)
    assert finding.message == in_a_day("8h30m")
    assert finding.span_start == local("2026-11-02T08:00")
    assert finding.span_end == local("2026-11-02T18:00")


@pytest.mark.parametrize(
    ("born", "config", "severities"),
    [
        pytest.param(AGED_17, GB, [VIOLATION] * 2, id="17"),
        pytest.param(AGED_16, GB, [NEEDS_REVIEW] * 2, id="16"),
        pytest.param(ADULT, GB, [], id="adult"),
        pytest.param(CHILD, GB, [], id="child"),
        pytest.param(
            AGED_17,
            gb_with_status("young_worker_hours", ParameterStatus.UNVERIFIED),
            [NEEDS_REVIEW] * 2,
            id="17, hours unverified",
        ),
        pytest.param(
            AGED_17,
            gb_with_status("young_worker_under_age", ParameterStatus.UNVERIFIED),
            [NEEDS_REVIEW] * 2,
            id="17, upper bound unverified",
        ),
        pytest.param(
            AGED_16,
            gb_with_status("minimum_working_age", ParameterStatus.IN_FORCE),
            [VIOLATION] * 2,
            id="16, minimum age verified",
        ),
    ],
)
def test_every_entry_used_affects_severity_but_only_the_hours_are_cited(
    born: date, config: ResolvedConfig, severities: list[Severity]
) -> None:
    # One long day and one long week.
    shifts = worked(LONG_DAY) + days_of(8, 3, 6)
    findings = check([worker(born)], shifts, config)
    assert [finding.severity for finding in findings] == severities
    cited = GB.young_worker_hours.cited_for_young().source.citation
    assert all(finding.citation == cited for finding in findings)


@pytest.mark.parametrize(
    ("born", "shifts", "expected"),
    [
        pytest.param(date(2008, 11, 5), days_of(8, 2, 8), [], id="18 on Thursday"),
        pytest.param(
            date(2008, 11, 5),
            days_of(9, 4, 5),
            [in_a_day("9h00m")],
            id="long days before and on the birthday",
        ),
        pytest.param(
            date(2008, 11, 8),
            days_of(8, 2, 8),
            [in_the_week("48h00m")],
            id="18 on Sunday",
        ),
        pytest.param(TURNS_16_ON_3_NOV, days_of(8, 2, 7), [], id="16 on Tuesday"),
        pytest.param(
            TURNS_16_ON_3_NOV,
            days_of(8, 2, 8),
            [in_the_week("48h00m")],
            id="16 on Tuesday, works until Sunday",
        ),
    ],
)
def test_only_days_as_a_young_worker_count(
    born: date, shifts: tuple[Shift, ...], expected: list[str]
) -> None:
    assert messages(check([worker(born)], shifts)) == expected


@pytest.mark.parametrize(
    "born",
    [
        pytest.param(TURNS_17_ON_3_NOV, id="17 on Tuesday"),
        pytest.param(TURNS_16_ON_3_NOV, id="16 on Tuesday"),
    ],
)
def test_week_with_days_at_16_needs_review(born: date) -> None:
    (finding,) = check([worker(born)], days_of(8, 2, 8))
    assert finding.business_date == date(2026, 11, 2)
    assert finding.severity is NEEDS_REVIEW


def test_shift_past_midnight_counts_wholly_to_the_day_it_starts() -> None:
    shifts = worked(
        ("2026-11-02T20:00", "2026-11-03T05:00"),
        ("2026-11-03T18:00", "2026-11-03T22:00"),
    )
    (finding,) = check([YOUNG], shifts)
    assert finding.business_date == date(2026, 11, 2)
    assert finding.message == in_a_day("9h00m")
    assert finding.span_end == local("2026-11-03T05:00")


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        pytest.param("2026-11-08T23:59", [in_the_week("41h01m")], id="23:59 on Sunday"),
        pytest.param("2026-11-09T00:00", [], id="00:00 on Monday"),
    ],
)
def test_shift_counts_to_the_week_it_starts_in(start: str, expected: list[str]) -> None:
    night = worked((start, "2026-11-09T01:00"))
    assert messages(check([YOUNG], days_of(8, 2, 6) + night)) == expected


@pytest.mark.parametrize(
    ("span", "expected"),
    [
        pytest.param(
            ("2026-03-28T22:00", "2026-03-29T07:00"),
            [],
            id="spring, 9h by the clock is 8h",
        ),
        pytest.param(
            ("2026-10-24T22:00", "2026-10-25T06:00"),
            [in_a_day("9h00m")],
            id="autumn, 8h by the clock is 9h",
        ),
    ],
)
def test_working_time_over_a_clock_change(span: Span, expected: list[str]) -> None:
    assert messages(check([YOUNG], worked(span))) == expected


def test_a_day_and_its_week_can_both_be_over() -> None:
    shifts = worked(("2026-11-02T09:00", "2026-11-02T19:00")) + days_of(8, 3, 6)
    findings = check([YOUNG], shifts)
    assert messages(findings) == [in_the_week("42h00m"), in_a_day("10h00m")]
    assert {finding.business_date for finding in findings} == {date(2026, 11, 2)}


@pytest.mark.parametrize(
    ("born", "shifts", "expected"),
    [
        pytest.param(date(2000, 1, 1), days_of(3, 2, 4), [], id="at both limits"),
        pytest.param(
            date(2000, 1, 1),
            days_of(4, 2, 2),
            [in_a_day("4h00m", allowed="3h")],
            id="over the daily limit",
        ),
        pytest.param(
            date(2000, 1, 1),
            days_of(3, 2, 5),
            [in_the_week("12h00m", allowed="9h")],
            id="over the weekly limit",
        ),
        pytest.param(AGED_17, days_of(4, 2, 5), [], id="17 is a child in ZZ"),
    ],
)
def test_limits_and_ages_come_from_the_configuration(
    zz_config: JurisdictionConfig,
    born: date,
    shifts: tuple[Shift, ...],
    expected: list[str],
) -> None:
    # An employee can only belong to a known jurisdiction, so ZZ's figures borrow GB.
    zz = resolve(zz_config, date(2026, 1, 1)).model_copy(update={"jurisdiction": "GB"})
    assert messages(check([worker(born)], shifts, zz)) == expected


def test_employee_of_another_jurisdiction_is_skipped() -> None:
    irish = worker(AGED_17, jurisdiction=Jurisdiction.IE)
    assert check([irish], worked(LONG_DAY)) == []


def test_rota_without_shifts_has_no_findings() -> None:
    assert check([YOUNG], []) == []


def test_declared_period_changes_nothing() -> None:
    shifts = worked(LONG_DAY) + days_of(8, 3, 6)
    # The week sticks out of this period, which matters to weekly rest only.
    declared = Period(start=date(2026, 11, 2), end=date(2026, 11, 6))
    findings = check([YOUNG], shifts)
    assert len(findings) == 2
    assert check([YOUNG], shifts, period=declared) == findings


@st.composite
def ten_days_of_everyone(draw: st.DrawFn) -> list[Shift]:
    shifts: list[Shift] = []
    for employee in WORKERS:
        for number in sorted(draw(st.sets(st.integers(0, 9), min_size=4))):
            day = date(2026, 11, 2) + timedelta(days=number)
            start, length = draw(st.integers(6, 11)), draw(st.integers(5, 11))
            span = (f"{day}T{start:02}:00", f"{day}T{start + length}:00")
            unpaid = draw(st.integers(0, 90))
            shifts += worked(span, employee_id=employee.id, unpaid=unpaid)
    return shifts


def totals_over(shifts: Sequence[Shift]) -> set[tuple[str, date, bool]]:
    # A Monday can have a finding of its own and one for its week.
    return {
        (finding.employee_id, finding.business_date, "in a day" in finding.message)
        for finding in check(WORKERS, shifts)
    }


@given(shifts=ten_days_of_everyone(), data=st.data())
def test_removing_a_shift_never_adds_a_finding(
    shifts: list[Shift], data: st.DataObject
) -> None:
    index = data.draw(st.integers(0, len(shifts) - 1))
    fewer = shifts[:index] + shifts[index + 1 :]
    assert totals_over(fewer) <= totals_over(shifts)


@given(shifts=ten_days_of_everyone(), data=st.data())
def test_a_longer_unpaid_break_never_adds_a_finding(
    shifts: list[Shift], data: st.DataObject
) -> None:
    index = data.draw(st.integers(0, len(shifts) - 1))
    shift = shifts[index]
    limit = (shift.end - shift.start) // timedelta(minutes=1) - 1
    longer = data.draw(st.integers(shift.unpaid_break_minutes, limit))
    eased = [*shifts]
    eased[index] = shift.model_copy(update={"unpaid_break_minutes": longer})
    assert totals_over(eased) <= totals_over(shifts)


@given(shifts=ten_days_of_everyone())
def test_reversing_the_input_does_not_change_the_findings(shifts: list[Shift]) -> None:
    forwards = sorted(check(WORKERS, shifts), key=Finding.sort_key)
    backwards = sorted(check(WORKERS[::-1], shifts[::-1]), key=Finding.sort_key)
    assert forwards == backwards
