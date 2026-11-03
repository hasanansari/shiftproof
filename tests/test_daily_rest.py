from collections.abc import Sequence
from datetime import date, datetime
from operator import attrgetter
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given
from hypothesis import strategies as st

from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import ParameterStatus
from shiftproof.model import Employee, Finding, Jurisdiction, Rota, Severity, Shift
from shiftproof.rules.daily_rest import DailyRest

LONDON = ZoneInfo("Europe/London")
GB = load_jurisdiction(Jurisdiction.GB, date(2026, 11, 2))

ADULT = date(1990, 1, 1)
AGED_17 = date(2009, 6, 1)
AGED_16 = date(2010, 6, 1)
CHILD = date(2012, 1, 1)
TURNS_18_ON_2_NOV = date(2008, 11, 2)
TURNS_18_ON_3_NOV = date(2008, 11, 3)
TURNS_17_ON_3_NOV = date(2009, 11, 3)
TURNS_16_ON_3_NOV = date(2010, 11, 3)

Span = tuple[str, str]

CLOSE_THEN_OPEN = (
    ("2026-11-02T15:00", "2026-11-02T23:00"),
    ("2026-11-03T07:00", "2026-11-03T15:00"),
)
RESTS_OF_9_10_AND_8_HOURS = (
    ("2026-11-02T14:00", "2026-11-02T23:00"),
    ("2026-11-03T08:00", "2026-11-03T17:00"),
    ("2026-11-04T03:00", "2026-11-04T12:00"),
    ("2026-11-04T20:00", "2026-11-05T05:00"),
)
TWO_LONG_DAYS = (
    ("2026-11-02T09:00", "2026-11-02T23:00"),
    ("2026-11-03T09:00", "2026-11-03T23:00"),
)


def local(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=LONDON)


def worked(*spans: Span, employee_id: str = "e1") -> tuple[Shift, ...]:
    return tuple(
        Shift(employee_id=employee_id, start=local(start), end=local(end))
        for start, end in spans
    )


def worker(
    born: date = ADULT,
    jurisdiction: Jurisdiction = Jurisdiction.GB,
    employee_id: str = "e1",
) -> Employee:
    return Employee(id=employee_id, date_of_birth=born, jurisdiction=jurisdiction)


def check(
    employees: Sequence[Employee],
    shifts: Sequence[Shift],
    config: ResolvedConfig = GB,
) -> list[Finding]:
    rota = Rota(id="r1", employees=tuple(employees), shifts=tuple(shifts))
    return DailyRest().check(rota, config)


def message(longest: str, required: str) -> str:
    return (
        f"longest rest in the 24 hours from a shift start is {longest}, "
        f"{required} required"
    )


def gb_with_status(group: str, status: ParameterStatus) -> ResolvedConfig:
    entry = getattr(GB, group).model_copy(update={"status": status})
    return GB.model_copy(update={group: entry})


def test_close_then_open_is_one_cited_finding() -> None:
    (finding,) = check([worker()], worked(*CLOSE_THEN_OPEN))
    assert finding == Finding(
        rule_id="daily_rest",
        severity=Severity.VIOLATION,
        employee_id="e1",
        business_date=date(2026, 11, 2),
        span_start=local("2026-11-02T15:00"),
        span_end=local("2026-11-03T15:00"),
        message=message("8h00m", "11h"),
        citation="Working Time Regulations 1998, reg. 10",
    )


@pytest.mark.parametrize(
    ("born", "next_start", "messages"),
    [
        pytest.param(TURNS_18_ON_2_NOV, "04:00", [], id="adult 11h"),
        pytest.param(
            TURNS_18_ON_2_NOV, "03:59", [message("10h59m", "11h")], id="adult 10h59m"
        ),
        pytest.param(TURNS_18_ON_3_NOV, "05:00", [], id="young 12h"),
        pytest.param(
            TURNS_18_ON_3_NOV, "04:59", [message("11h59m", "12h")], id="young 11h59m"
        ),
    ],
)
def test_required_rest_depends_on_age_when_the_window_starts(
    born: date, next_start: str, messages: list[str]
) -> None:
    shifts = worked(
        ("2026-11-02T09:00", "2026-11-02T17:00"),
        (f"2026-11-03T{next_start}", "2026-11-03T10:00"),
    )
    assert [finding.message for finding in check([worker(born)], shifts)] == messages


@pytest.mark.parametrize(
    "spans",
    [
        pytest.param(
            (
                ("2026-11-02T09:00", "2026-11-02T13:00"),
                ("2026-11-02T17:00", "2026-11-02T21:00"),
                ("2026-11-03T09:00", "2026-11-03T13:00"),
                ("2026-11-03T17:00", "2026-11-03T21:00"),
            ),
            id="split shift with 12h overnight",
        ),
        pytest.param(
            (
                ("2026-11-02T20:00", "2026-11-02T23:00"),
                ("2026-11-03T05:00", "2026-11-03T09:00"),
            ),
            id="6h overnight then 11h",
        ),
    ],
)
def test_one_long_enough_rest_in_each_window_passes(spans: tuple[Span, ...]) -> None:
    assert check([worker()], worked(*spans)) == []


def test_split_shift_with_a_short_night_is_one_finding() -> None:
    shifts = worked(
        ("2026-11-02T09:00", "2026-11-02T13:00"),
        ("2026-11-02T17:00", "2026-11-02T23:00"),
        ("2026-11-03T09:00", "2026-11-03T13:00"),
        ("2026-11-03T17:00", "2026-11-03T21:00"),
    )
    (finding,) = check([worker()], shifts)
    assert finding.message == message("10h00m", "11h")
    assert finding.span_start == local("2026-11-02T09:00")
    assert finding.span_end == local("2026-11-03T17:00")


def test_consecutive_short_rests_merge_into_one_finding() -> None:
    (finding,) = check([worker()], worked(*RESTS_OF_9_10_AND_8_HOURS))
    assert finding.message == message("10h00m", "11h")
    assert finding.business_date == date(2026, 11, 2)
    assert finding.span_start == local("2026-11-02T14:00")
    assert finding.span_end == local("2026-11-05T03:00")


@pytest.mark.parametrize(
    ("born", "severity"),
    [
        pytest.param(TURNS_17_ON_3_NOV, Severity.NEEDS_REVIEW, id="turns 17"),
        pytest.param(TURNS_18_ON_3_NOV, Severity.VIOLATION, id="turns 18"),
    ],
)
def test_merged_finding_is_judged_by_its_first_window(
    born: date, severity: Severity
) -> None:
    (finding,) = check([worker(born)], worked(*RESTS_OF_9_10_AND_8_HOURS))
    assert finding.message == message("10h00m", "12h")
    assert finding.severity is severity


def test_windows_that_only_touch_stay_separate() -> None:
    findings = check([worker()], worked(*TWO_LONG_DAYS))
    dates = [finding.business_date for finding in findings]
    assert dates == [date(2026, 11, 2), date(2026, 11, 3)]


def test_shift_past_midnight_is_dated_to_its_start() -> None:
    shifts = worked(
        ("2026-11-02T20:00", "2026-11-03T04:00"),
        ("2026-11-03T12:00", "2026-11-03T20:00"),
    )
    (finding,) = check([worker()], shifts)
    assert finding.business_date == date(2026, 11, 2)


@pytest.mark.parametrize(
    ("spans", "messages"),
    [
        pytest.param(
            (
                ("2026-03-28T14:00", "2026-03-28T22:00"),
                ("2026-03-29T09:00", "2026-03-29T17:00"),
            ),
            [message("10h00m", "11h")],
            id="spring, 11h by the clock is 10h",
        ),
        pytest.param(
            (
                ("2026-10-24T14:00", "2026-10-24T22:00"),
                ("2026-10-25T08:00", "2026-10-25T16:00"),
            ),
            [],
            id="autumn, 10h by the clock is 11h",
        ),
    ],
)
def test_rest_over_a_clock_change(spans: tuple[Span, ...], messages: list[str]) -> None:
    findings = check([worker()], worked(*spans))
    assert [finding.message for finding in findings] == messages


@pytest.mark.parametrize(
    "employee",
    [
        pytest.param(worker(jurisdiction=Jurisdiction.IE), id="other jurisdiction"),
        pytest.param(worker(CHILD), id="child"),
    ],
)
def test_employee_out_of_scope_is_skipped(employee: Employee) -> None:
    assert check([employee], worked(*CLOSE_THEN_OPEN)) == []


def test_child_is_judged_from_the_day_they_become_a_young_worker() -> None:
    (finding,) = check([worker(TURNS_16_ON_3_NOV)], worked(*TWO_LONG_DAYS))
    assert finding.business_date == date(2026, 11, 3)


def test_rota_without_shifts_has_no_findings() -> None:
    assert check([worker()], []) == []


@pytest.mark.parametrize(
    ("born", "config", "severity"),
    [
        pytest.param(ADULT, GB, Severity.VIOLATION, id="adult"),
        pytest.param(
            ADULT,
            gb_with_status("daily_rest", ParameterStatus.UNVERIFIED),
            Severity.NEEDS_REVIEW,
            id="adult, hours unverified",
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
def test_every_entry_used_affects_severity_but_only_daily_rest_is_cited(
    born: date, config: ResolvedConfig, severity: Severity
) -> None:
    (finding,) = check([worker(born)], worked(*CLOSE_THEN_OPEN), config)
    assert finding.severity is severity
    assert finding.citation == GB.daily_rest.source.citation


@pytest.mark.parametrize(
    ("born", "outcomes"),
    [
        pytest.param(date(2011, 11, 3), [], id="15 tomorrow"),
        pytest.param(date(2011, 11, 2), [], id="15 today"),
        pytest.param(date(2010, 11, 3), [], id="16 tomorrow"),
        pytest.param(
            date(2010, 11, 2), [(Severity.NEEDS_REVIEW, "12h")], id="16 today"
        ),
        pytest.param(
            date(2009, 11, 3), [(Severity.NEEDS_REVIEW, "12h")], id="17 tomorrow"
        ),
        pytest.param(date(2009, 11, 2), [(Severity.VIOLATION, "12h")], id="17 today"),
        pytest.param(
            date(2008, 11, 3), [(Severity.VIOLATION, "12h")], id="18 tomorrow"
        ),
        pytest.param(date(2008, 11, 2), [(Severity.VIOLATION, "11h")], id="18 today"),
    ],
)
def test_outcome_on_both_sides_of_each_birthday(
    born: date, outcomes: list[tuple[Severity, str]]
) -> None:
    findings = check([worker(born)], worked(*CLOSE_THEN_OPEN))
    assert [(finding.severity, finding.message) for finding in findings] == [
        (severity, message("8h00m", required)) for severity, required in outcomes
    ]


@given(
    shuffled=st.permutations(
        worked(*RESTS_OF_9_10_AND_8_HOURS) + worked(*TWO_LONG_DAYS, employee_id="e2")
    )
)
def test_findings_do_not_depend_on_shift_order(shuffled: list[Shift]) -> None:
    pair = [worker(), worker(employee_id="e2")]
    in_order = check(pair, sorted(shuffled, key=attrgetter("start")))
    assert [finding.employee_id for finding in in_order] == ["e1", "e2", "e2"]
    assert check(pair, shuffled) == in_order
