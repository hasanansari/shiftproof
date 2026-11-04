from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from functools import partial

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shiftproof.config.resolve import ResolvedConfig, resolve
from shiftproof.config.schema import JurisdictionConfig, ParameterStatus
from shiftproof.model import Employee, Finding, Jurisdiction, Severity, Shift
from shiftproof.rules.breaks import Breaks
from tests import builders
from tests.builders import (
    ADULT,
    AGED_16,
    AGED_17,
    CHILD,
    GB,
    TURNS_16_ON_3_NOV,
    TURNS_18_ON_3_NOV,
    Span,
    gb_with_status,
    local,
    worked,
    worker,
)

check = partial(builders.check, Breaks())

NINE_TO_HALF_FOUR = ("2026-11-02T09:00", "2026-11-02T16:30")
NEXT_NINE_TO_HALF_FOUR = ("2026-11-03T09:00", "2026-11-03T16:30")
SPRING_FORWARD = datetime(2026, 3, 28, 6, tzinfo=UTC)
LOWEST_THRESHOLD_MINUTES = 270
WORKERS = (
    worker(),
    worker(AGED_17, employee_id="e2"),
    worker(AGED_16, employee_id="e3"),
)


def message(working_time: str, longest: str, required: str) -> str:
    return (
        f"{working_time} of working time, longest break {longest}, {required} required"
    )


def messages(findings: Sequence[Finding]) -> list[str]:
    return [finding.message for finding in findings]


def from_nine(end: str, unpaid: int) -> tuple[Shift, ...]:
    return worked(("2026-11-02T09:00", f"2026-11-02T{end}"), unpaid=unpaid)


def test_long_shift_without_a_break_is_one_cited_finding() -> None:
    (finding,) = check([worker()], worked(NINE_TO_HALF_FOUR))
    assert finding == Finding(
        rule_id="breaks",
        severity=Severity.VIOLATION,
        employee_id="e1",
        business_date=date(2026, 11, 2),
        span_start=local("2026-11-02T09:00"),
        span_end=local("2026-11-02T16:30"),
        message=message("7h30m", "0m", "20m"),
        citation="Working Time Regulations 1998, reg. 12",
    )


@pytest.mark.parametrize(
    ("born", "end", "unpaid", "expected"),
    [
        pytest.param(ADULT, "15:00", 0, [], id="adult 6h00"),
        pytest.param(
            ADULT, "15:01", 0, [message("6h01m", "0m", "20m")], id="adult 6h01"
        ),
        pytest.param(ADULT, "15:10", 10, [], id="adult 6h00 without the break"),
        pytest.param(ADULT, "17:00", 20, [], id="adult 20 minutes"),
        pytest.param(
            ADULT, "17:00", 19, [message("7h41m", "19m", "20m")], id="adult 19 minutes"
        ),
        pytest.param(AGED_17, "13:30", 0, [], id="young 4h30"),
        pytest.param(
            AGED_17, "13:31", 0, [message("4h31m", "0m", "30m")], id="young 4h31"
        ),
        pytest.param(AGED_17, "17:00", 30, [], id="young 30 minutes"),
        pytest.param(
            AGED_17,
            "17:00",
            29,
            [message("7h31m", "29m", "30m")],
            id="young 29 minutes",
        ),
    ],
)
def test_threshold_and_break_length(
    born: date, end: str, unpaid: int, expected: list[str]
) -> None:
    assert messages(check([worker(born)], from_nine(end, unpaid))) == expected


@pytest.mark.parametrize(
    ("born", "config", "severity"),
    [
        pytest.param(ADULT, GB, Severity.VIOLATION, id="adult"),
        pytest.param(
            ADULT,
            gb_with_status("breaks", ParameterStatus.UNVERIFIED),
            Severity.NEEDS_REVIEW,
            id="adult, breaks unverified",
        ),
        pytest.param(
            ADULT,
            gb_with_status("young_worker_under_age", ParameterStatus.UNVERIFIED),
            Severity.VIOLATION,
            id="adult, upper bound unverified",
        ),
        pytest.param(AGED_17, GB, Severity.VIOLATION, id="17"),
        pytest.param(
            AGED_17,
            gb_with_status("young_worker_under_age", ParameterStatus.UNVERIFIED),
            Severity.NEEDS_REVIEW,
            id="17, upper bound unverified",
        ),
        pytest.param(AGED_16, GB, Severity.NEEDS_REVIEW, id="16"),
        pytest.param(
            AGED_16,
            gb_with_status("minimum_working_age", ParameterStatus.IN_FORCE),
            Severity.VIOLATION,
            id="16, minimum age verified",
        ),
    ],
)
def test_every_entry_used_affects_severity_but_only_breaks_is_cited(
    born: date, config: ResolvedConfig, severity: Severity
) -> None:
    (finding,) = check([worker(born)], worked(NINE_TO_HALF_FOUR), config)
    assert finding.severity is severity
    assert finding.citation == GB.breaks.source.citation


@pytest.mark.parametrize(
    ("end", "unpaid", "expected"),
    [
        pytest.param("10:40", 0, [], id="at the first threshold"),
        pytest.param("11:00", 6, [message("1h54m", "6m", "7m")], id="over the first"),
        pytest.param("11:00", 7, [], id="over the first, 7 minutes"),
        pytest.param("12:27", 7, [], id="at the second threshold"),
        pytest.param("13:00", 7, [message("3h53m", "7m", "14m")], id="over both"),
        pytest.param("13:00", 14, [], id="over both, 14 minutes"),
    ],
)
def test_largest_break_among_the_exceeded_tiers_is_required(
    zz_config: JurisdictionConfig, end: str, unpaid: int, expected: list[str]
) -> None:
    # An employee can only belong to a known jurisdiction, so ZZ's figures borrow GB.
    zz = resolve(zz_config, date(2026, 1, 1)).model_copy(update={"jurisdiction": "GB"})
    assert messages(check([worker()], from_nine(end, unpaid), zz)) == expected


@pytest.mark.parametrize(
    ("shifts", "expected"),
    [
        pytest.param(
            worked(
                ("2026-11-02T09:00", "2026-11-02T13:00"),
                ("2026-11-02T14:00", "2026-11-02T18:00"),
            ),
            [],
            id="an hour off in the middle",
        ),
        pytest.param(
            worked(
                ("2026-11-02T09:00", "2026-11-02T13:00"),
                ("2026-11-02T13:20", "2026-11-02T17:00"),
            ),
            [],
            id="gap of 20 minutes",
        ),
        pytest.param(
            worked(
                ("2026-11-02T09:00", "2026-11-02T13:00"),
                ("2026-11-02T13:19", "2026-11-02T17:00"),
            ),
            [message("7h41m", "19m", "20m")],
            id="gap of 19 minutes",
        ),
        pytest.param(
            worked(
                ("2026-11-02T09:00", "2026-11-02T13:00"),
                ("2026-11-02T13:00", "2026-11-02T17:00"),
                unpaid=10,
            ),
            [message("7h40m", "10m", "20m")],
            id="two unpaid breaks of 10 minutes",
        ),
        pytest.param(
            worked(
                ("2026-11-02T09:00", "2026-11-02T12:30"),
                ("2026-11-02T12:30", "2026-11-02T16:00"),
            ),
            [message("7h00m", "0m", "20m")],
            id="two short shifts are one long day",
        ),
    ],
)
def test_longest_single_break_of_the_day_counts(
    shifts: tuple[Shift, ...], expected: list[str]
) -> None:
    findings = check([worker()], shifts)
    assert messages(findings) == expected
    assert all(finding.severity is Severity.VIOLATION for finding in findings)


@pytest.mark.parametrize(
    ("second_start", "severity"),
    [
        pytest.param("12:15", Severity.NEEDS_REVIEW, id="adds up to 30 minutes"),
        pytest.param("12:14", Severity.VIOLATION, id="adds up to 29 minutes"),
    ],
)
def test_split_break_of_a_young_worker_needs_review_if_it_adds_up(
    second_start: str, severity: Severity
) -> None:
    morning = worked(("2026-11-02T08:00", "2026-11-02T12:00"), unpaid=15)
    afternoon = worked((f"2026-11-02T{second_start}", "2026-11-02T17:00"))
    (finding,) = check([worker(AGED_17)], morning + afternoon)
    assert finding.message.endswith("longest break 15m, 30m required")
    assert finding.severity is severity


def test_finding_spans_every_shift_of_the_day() -> None:
    shifts = worked(
        ("2026-11-02T09:00", "2026-11-02T12:00"),
        ("2026-11-02T12:10", "2026-11-02T15:00"),
        ("2026-11-02T15:10", "2026-11-02T18:00"),
    )
    (finding,) = check([worker()], shifts)
    assert finding.span_start == local("2026-11-02T09:00")
    assert finding.span_end == local("2026-11-02T18:00")


def test_gap_into_the_next_business_date_is_not_a_break() -> None:
    shifts = worked(
        ("2026-11-02T16:00", "2026-11-02T23:30"),
        ("2026-11-03T00:30", "2026-11-03T04:00"),
    )
    (finding,) = check([worker()], shifts)
    assert finding.business_date == date(2026, 11, 2)
    assert finding.message == message("7h30m", "0m", "20m")
    assert finding.span_end == local("2026-11-02T23:30")


def test_shift_past_midnight_is_one_day_dated_to_its_start() -> None:
    (finding,) = check([worker()], worked(("2026-11-02T22:00", "2026-11-03T05:00")))
    assert finding.business_date == date(2026, 11, 2)
    assert finding.message == message("7h00m", "0m", "20m")
    assert finding.span_end == local("2026-11-03T05:00")


@pytest.mark.parametrize(
    ("span", "expected"),
    [
        pytest.param(
            ("2026-03-28T22:00", "2026-03-29T05:00"),
            [],
            id="spring, 7h by the clock is 6h",
        ),
        pytest.param(
            ("2026-10-24T22:00", "2026-10-25T04:00"),
            [message("7h00m", "0m", "20m")],
            id="autumn, 6h by the clock is 7h",
        ),
    ],
)
def test_working_time_over_a_clock_change(span: Span, expected: list[str]) -> None:
    assert messages(check([worker()], worked(span))) == expected


@pytest.mark.parametrize(
    "employee",
    [
        pytest.param(worker(jurisdiction=Jurisdiction.IE), id="other jurisdiction"),
        pytest.param(worker(CHILD), id="child"),
    ],
)
def test_employee_out_of_scope_is_skipped(employee: Employee) -> None:
    assert check([employee], worked(NINE_TO_HALF_FOUR)) == []


@pytest.mark.parametrize(
    ("born", "expected"),
    [
        pytest.param(
            TURNS_16_ON_3_NOV,
            [(date(2026, 11, 3), message("7h30m", "0m", "30m"))],
            id="child becomes young",
        ),
        pytest.param(
            TURNS_18_ON_3_NOV,
            [
                (date(2026, 11, 2), message("7h30m", "0m", "30m")),
                (date(2026, 11, 3), message("7h30m", "0m", "20m")),
            ],
            id="young becomes adult",
        ),
    ],
)
def test_each_day_is_judged_at_the_age_on_that_day(
    born: date, expected: list[tuple[date, str]]
) -> None:
    findings = check([worker(born)], worked(NINE_TO_HALF_FOUR, NEXT_NINE_TO_HALF_FOUR))
    assert [(finding.business_date, finding.message) for finding in findings] == (
        expected
    )


def test_rota_without_shifts_has_no_findings() -> None:
    assert check([worker()], []) == []


def test_one_finding_per_employee_and_day_in_sorted_order() -> None:
    both_days = (NEXT_NINE_TO_HALF_FOUR, NINE_TO_HALF_FOUR)
    shifts = worked(*both_days, employee_id="e2") + worked(*both_days)
    findings = check([worker(employee_id="e2"), worker()], shifts)
    in_order = sorted(findings, key=Finding.sort_key)
    assert [
        (finding.business_date.day, finding.employee_id) for finding in in_order
    ] == [
        (2, "e1"),
        (2, "e2"),
        (3, "e1"),
        (3, "e2"),
    ]


def shift_from(start: datetime, minutes: int, unpaid: int, employee_id: str) -> Shift:
    end = start + timedelta(minutes=minutes)
    return Shift(
        employee_id=employee_id,
        start=start.astimezone(builders.LONDON),
        end=end.astimezone(builders.LONDON),
        unpaid_break_minutes=unpaid,
    )


@st.composite
def shifts_of_everyone(draw: st.DrawFn) -> list[Shift]:
    shifts = []
    for employee in WORKERS:
        moment = SPRING_FORWARD
        for _ in range(draw(st.integers(0, 4))):
            minutes = draw(st.integers(2, 600))
            unpaid = draw(st.integers(0, min(40, minutes - 1)))
            shifts.append(shift_from(moment, minutes, unpaid, employee.id))
            moment += timedelta(minutes=minutes + draw(st.integers(0, 700)))
    return shifts


@given(shifts=shifts_of_everyone().filter(bool), data=st.data())
def test_a_longer_unpaid_break_never_adds_a_finding(
    shifts: list[Shift], data: st.DataObject
) -> None:
    index = data.draw(st.integers(0, len(shifts) - 1))
    shift = shifts[index]
    limit = (shift.end - shift.start) // timedelta(minutes=1) - 1
    longer = data.draw(st.integers(shift.unpaid_break_minutes, limit))
    eased = [*shifts]
    eased[index] = shift.model_copy(update={"unpaid_break_minutes": longer})
    before, after = (
        {(finding.employee_id, finding.business_date) for finding in check(WORKERS, s)}
        for s in (shifts, eased)
    )
    assert after <= before


@given(shifts=shifts_of_everyone())
def test_shift_order_does_not_change_the_findings(shifts: list[Shift]) -> None:
    forwards = sorted(check(WORKERS, shifts), key=Finding.sort_key)
    backwards = sorted(check(WORKERS, shifts[::-1]), key=Finding.sort_key)
    assert forwards == backwards


@given(
    days=st.lists(
        st.tuples(
            st.integers(1, LOWEST_THRESHOLD_MINUTES - 1),
            st.integers(0, 120),
            st.integers(1, LOWEST_THRESHOLD_MINUTES),
        ),
        max_size=5,
    )
)
def test_no_day_over_the_lowest_threshold_means_no_findings(
    days: list[tuple[int, int, int]],
) -> None:
    shifts = []
    for number, (first, gap, wanted) in enumerate(days):
        start = SPRING_FORWARD + timedelta(days=number)
        second = min(wanted, LOWEST_THRESHOLD_MINUTES - first)
        later = start + timedelta(minutes=first + gap)
        for employee in WORKERS:
            shifts.append(shift_from(start, first, 0, employee.id))
            shifts.append(shift_from(later, second, 0, employee.id))
    assert check(WORKERS, shifts) == []
