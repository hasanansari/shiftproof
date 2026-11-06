import re
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from shiftproof.model import Employee, Jurisdiction, Period, Rota, Shift

LONDON = ZoneInfo("Europe/London")


def employee(employee_id: str = "e1") -> Employee:
    return Employee(
        id=employee_id,
        date_of_birth=date(1990, 1, 1),
        jurisdiction=Jurisdiction.GB,
    )


def shift(start: str, end: str, employee_id: str = "e1") -> Shift:
    return Shift(
        employee_id=employee_id,
        start=datetime.fromisoformat(start),
        end=datetime.fromisoformat(end),
    )


def rota(*shifts: Shift, employees: tuple[Employee, ...] = (employee(),)) -> Rota:
    return Rota(id="r1", employees=employees, shifts=shifts)


def test_defaults() -> None:
    assert rota().timezone == "Europe/London"
    assert rota().period is None
    assert employee().opted_out_of_48h_limit is False
    day = shift("2026-03-02T09:00+00:00", "2026-03-02T17:00+00:00")
    assert day.unpaid_break_minutes == 0


@pytest.mark.parametrize("field", ["start", "end"])
def test_naive_datetime_is_rejected(field: str) -> None:
    times = {"start": "2026-03-02T09:00+00:00", "end": "2026-03-02T17:00+00:00"}
    times[field] = times[field].removesuffix("+00:00")
    with pytest.raises(ValidationError, match="timezone info"):
        shift(**times)


@pytest.mark.parametrize("end", ["2026-03-02T09:00+00:00", "2026-03-02T08:00+00:00"])
def test_end_must_be_after_start(end: str) -> None:
    with pytest.raises(ValidationError, match="end must be after"):
        shift("2026-03-02T09:00+00:00", end)


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"unpaid_break_minutes": -1}, "greater than or equal to 0"),
        ({"unpaid_break_mins": 30}, "Extra inputs are not permitted"),
    ],
)
def test_bad_shift_field_is_rejected(extra: dict[str, int], message: str) -> None:
    payload = {
        "employee_id": "e1",
        "start": "2026-03-02T09:00+00:00",
        "end": "2026-03-02T17:00+00:00",
    }
    with pytest.raises(ValidationError, match=message):
        Shift.model_validate(payload | extra)


def day_shift_with_break(minutes: int) -> Shift:
    return Shift.model_validate(
        {
            "employee_id": "e1",
            "start": "2026-03-02T09:00Z",
            "end": "2026-03-02T17:00Z",
            "unpaid_break_minutes": minutes,
        }
    )


@pytest.mark.parametrize("minutes", [480, 481, 10**30])
def test_break_not_shorter_than_the_shift_is_rejected(minutes: int) -> None:
    with pytest.raises(ValidationError, match="shorter than the shift"):
        day_shift_with_break(minutes)


def test_break_one_minute_shorter_than_the_shift_is_accepted() -> None:
    assert day_shift_with_break(479).unpaid_break_minutes == 479


def test_shift_for_unknown_employee_is_rejected() -> None:
    stray = shift("2026-03-02T09:00+00:00", "2026-03-02T17:00+00:00", "ghost")
    with pytest.raises(ValidationError, match="unknown employees"):
        rota(stray)


def test_duplicate_employee_ids_are_rejected() -> None:
    with pytest.raises(ValidationError, match="duplicate employee ids"):
        rota(employees=(employee("e1"), employee("e1")))


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param("2026-03-02T16:00Z", "2026-03-02T20:00Z", id="starts inside"),
        pytest.param("2026-03-02T08:00Z", "2026-03-02T10:00Z", id="ends inside"),
        pytest.param("2026-03-02T10:00Z", "2026-03-02T11:00Z", id="contained"),
        pytest.param("2026-03-02T09:00Z", "2026-03-02T17:00Z", id="identical"),
        pytest.param("2026-03-02T17:30+01:00", "2026-03-02T18:30+01:00", id="offset"),
    ],
)
def test_overlapping_shifts_are_rejected(start: str, end: str) -> None:
    day = shift("2026-03-02T09:00Z", "2026-03-02T17:00Z")
    with pytest.raises(ValidationError, match="overlapping shifts"):
        rota(shift(start, end), day)


def test_back_to_back_shifts_are_allowed() -> None:
    morning = shift("2026-03-02T09:00Z", "2026-03-02T13:00Z")
    afternoon = shift("2026-03-02T13:00Z", "2026-03-02T17:00Z")
    assert rota(morning, afternoon).shifts == (morning, afternoon)


def test_different_employees_may_work_at_the_same_time() -> None:
    first = shift("2026-03-02T09:00Z", "2026-03-02T17:00Z", "e1")
    second = shift("2026-03-02T09:00Z", "2026-03-02T17:00Z", "e2")
    both = rota(first, second, employees=(employee("e1"), employee("e2")))
    assert both.shifts == (first, second)


@pytest.mark.parametrize("name", ["Europe/Londinium", "europe/london", ""])
def test_unknown_timezone_is_rejected(name: str) -> None:
    with pytest.raises(ValidationError, match="unknown IANA timezone"):
        Rota(id="r1", timezone=name, employees=(), shifts=())


def test_rota_is_immutable() -> None:
    frozen = rota()
    with pytest.raises(ValidationError, match="frozen"):
        frozen.id = "other"  # type: ignore[misc]  # the write is under test


def test_shift_through_autumn_clock_change_is_accepted() -> None:
    # 01:15 reads earlier than 01:30 but is 45 minutes later in real time.
    night = Shift(
        employee_id="e1",
        start=datetime(2026, 10, 25, 1, 30, tzinfo=LONDON),
        end=datetime(2026, 10, 25, 1, 15, fold=1, tzinfo=LONDON),
    )
    assert night.end - night.start == timedelta(minutes=45)


def test_spring_clock_change_does_not_add_an_hour() -> None:
    night = Shift(
        employee_id="e1",
        start=datetime(2026, 3, 29, 0, 30, tzinfo=LONDON),
        end=datetime(2026, 3, 29, 2, 30, tzinfo=LONDON),
    )
    assert night.end - night.start == timedelta(hours=1)


def test_overnight_shift_belongs_to_the_day_it_starts() -> None:
    night = shift("2026-03-02T22:00Z", "2026-03-03T06:00Z")
    assert rota(night).business_date(night) == date(2026, 3, 2)


def test_business_date_is_local_to_the_rota_timezone() -> None:
    # 23:30 UTC in July is already 00:30 the next day in London.
    late = shift("2026-07-06T23:30Z", "2026-07-07T04:00Z")
    assert rota(late).business_date(late) == date(2026, 7, 7)


def test_json_round_trip_keeps_offsets() -> None:
    original = rota(shift("2026-07-06T09:00+01:00", "2026-07-06T17:30+01:00"))
    payload = original.model_dump_json()
    assert '"2026-07-06T09:00:00+01:00"' in payload
    restored = Rota.model_validate_json(payload)
    assert restored == original
    assert restored.model_dump_json() == payload


@given(
    start=st.datetimes(
        # Hypothesis takes naive bounds and attaches the zone itself.
        min_value=datetime(2000, 1, 1),  # noqa: DTZ001
        max_value=datetime(2100, 1, 1),  # noqa: DTZ001
        timezones=st.timezones(),
    ),
    minutes=st.integers(min_value=1, max_value=24 * 60),
)
def test_shift_in_any_zone_survives_round_trip(start: datetime, minutes: int) -> None:
    end = start.astimezone(UTC) + timedelta(minutes=minutes)
    original = Shift(employee_id="e1", start=start, end=end)
    restored = Shift.model_validate_json(original.model_dump_json())
    assert restored.model_dump_json() == original.model_dump_json()
    assert original.end - original.start == timedelta(minutes=minutes)
    assert restored.end - restored.start == timedelta(minutes=minutes)


FIRST_WEEK_OF_JUNE = Period(start=date(2026, 6, 1), end=date(2026, 6, 7))


def rota_in_june(start: str, end: str) -> Rota:
    return Rota(
        id="r1",
        period=FIRST_WEEK_OF_JUNE,
        employees=(employee(),),
        shifts=(shift(start, end),),
    )


def test_period_may_be_a_single_day() -> None:
    day = date(2026, 6, 1)
    assert Period(start=day, end=day).includes(day)


def test_period_must_not_end_before_it_starts() -> None:
    with pytest.raises(ValidationError, match="end must not be before start"):
        Period(start=date(2026, 6, 2), end=date(2026, 6, 1))


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(
            "2026-06-01T00:00+01:00", "2026-06-01T08:00+01:00", id="first minute"
        ),
        pytest.param(
            "2026-05-31T23:00+00:00", "2026-06-01T07:00+00:00", id="first minute in UTC"
        ),
        pytest.param("2026-06-07T09:00+01:00", "2026-06-07T17:00+01:00", id="last day"),
        pytest.param(
            "2026-06-07T22:00+01:00",
            "2026-06-08T06:00+01:00",
            id="past the last midnight",
        ),
    ],
)
def test_shift_may_start_on_any_day_of_the_period(start: str, end: str) -> None:
    assert rota_in_june(start, end).period == FIRST_WEEK_OF_JUNE


@pytest.mark.parametrize(
    ("start", "end"),
    [
        pytest.param(
            "2026-05-31T23:59+01:00", "2026-06-01T08:00+01:00", id="a minute early"
        ),
        pytest.param(
            "2026-06-08T00:00+01:00", "2026-06-08T08:00+01:00", id="a minute late"
        ),
    ],
)
def test_shift_outside_the_period_is_rejected(start: str, end: str) -> None:
    message = (
        f"shift of employee 'e1' starting {start.replace('+', ':00+')} "
        "is outside the period 2026-06-01 to 2026-06-07"
    )
    with pytest.raises(ValidationError, match=re.escape(message)):
        rota_in_june(start, end)
