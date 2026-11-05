from datetime import date

from shiftproof.model import Rota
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
