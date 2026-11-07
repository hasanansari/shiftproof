from datetime import UTC, date, datetime

from shiftproof.model import Rota, Shift
from shiftproof.selection import shifts_by_business_date, shifts_by_week
from tests.builders import worked, worker


def test_shifts_are_grouped_by_the_date_they_start_on() -> None:
    morning, evening, next_day = worked(
        ("2026-11-02T09:00", "2026-11-02T13:00"),
        ("2026-11-02T20:00", "2026-11-03T02:00"),
        ("2026-11-03T12:00", "2026-11-03T18:00"),
    )
    someone_else = worked(("2026-11-02T10:00", "2026-11-02T12:00"), employee_id="e2")
    rota = Rota(
        id="r1",
        employees=(worker(), worker(employee_id="e2")),
        shifts=(next_day, evening, *someone_else, morning),
    )
    assert shifts_by_business_date(rota, worker()) == {
        date(2026, 11, 2): [morning, evening],
        date(2026, 11, 3): [next_day],
    }


def test_shifts_are_grouped_by_the_week_they_start_in() -> None:
    monday, sunday_night, next_monday = worked(
        ("2026-11-02T00:00", "2026-11-02T08:00"),
        ("2026-11-08T23:59", "2026-11-09T07:00"),
        ("2026-11-09T18:00", "2026-11-09T22:00"),
    )
    rota = Rota(
        id="r1", employees=(worker(),), shifts=(next_monday, sunday_night, monday)
    )
    assert shifts_by_week(rota, worker()) == {
        date(2026, 11, 2): [monday, sunday_night],
        date(2026, 11, 9): [next_monday],
    }


def test_the_time_zone_of_the_rota_decides_the_date() -> None:
    # Midnight in London, where clocks are an hour ahead of the UTC times in the file.
    shift = Shift(
        employee_id="e1",
        start=datetime(2026, 6, 7, 23, tzinfo=UTC),
        end=datetime(2026, 6, 8, 5, tzinfo=UTC),
    )
    rota = Rota(id="r1", employees=(worker(),), shifts=(shift,))
    assert shifts_by_business_date(rota, worker()) == {date(2026, 6, 8): [shift]}
    assert shifts_by_week(rota, worker()) == {date(2026, 6, 8): [shift]}
