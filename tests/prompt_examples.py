"""One case of each suite, written by hand, for the recorded messages to a model.

The generator can change without changing them. Somebody works from Sunday into Monday,
which no generated case has.
"""

import json
from datetime import date

from shiftproof.model import Rota
from shiftproof.roster.brief import Brief, Slot
from tests.builders import AGED_17, TWO_WEEKS, Span, local, sick_call, worked, worker

SUNDAY_NIGHT = ("2026-11-08T22:00", "2026-11-09T06:00")
MONDAY = ("2026-11-09T09:00", "2026-11-09T17:00")
TUESDAY = ("2026-11-10T10:00", "2026-11-10T16:00")
TEAM = (worker(employee_id="e01"), worker(AGED_17, employee_id="e02"))

ROTA = Rota(
    id="case-001",
    period=TWO_WEEKS,
    employees=TEAM,
    shifts=(
        *worked(SUNDAY_NIGHT, employee_id="e01", unpaid=30),
        *worked(MONDAY, TUESDAY, employee_id="e02", unpaid=45),
    ),
)
SICK_CALL = sick_call(SUNDAY_NIGHT, TEAM, ROTA.shifts)


def slot(name: str, span: Span) -> Slot:
    start, end = map(local, span)
    return Slot(id=name, start=start, end=end)


WEEK = Brief(
    id="roster-001",
    timezone="Europe/London",
    period=TWO_WEEKS,
    employees=TEAM,
    slots=(slot("s01", SUNDAY_NIGHT), slot("s02", MONDAY), slot("s03", TUESDAY)),
)

Document = dict[str, object]


def _without(entry: Document, *names: str) -> Document:
    return {name: value for name, value in entry.items() if name not in names}


def data_in(message: str) -> Document:
    """The JSON at the end of a message."""
    data: Document = json.loads(message[message.index('{\n  "timezone"') :])
    return data


def entries_in(data: Document, name: str) -> list[Document]:
    entries = data[name]
    assert isinstance(entries, list)
    return entries


def without_weekdays(data: Document, name: str) -> Document:
    """What a rota or a brief can be read from, since they have no field for a day."""
    period = data["period"]
    assert isinstance(period, dict)
    entries = [_without(entry, "day") for entry in entries_in(data, name)]
    return {**data, "period": _without(period, "start_day", "end_day"), name: entries}


def weekday_by_counting(day: date) -> str:
    """Counts from 2 November 2026, a Monday, without asking Python for weekdays."""
    names = ("Mon", "Tues", "Wednes", "Thurs", "Fri", "Satur", "Sun")
    return f"{names[(day - date(2026, 11, 2)).days % 7]}day"
