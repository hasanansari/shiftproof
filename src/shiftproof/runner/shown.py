"""The data of a case as a model reads it, with the weekday of every shift and slot."""

from datetime import date

from shiftproof.model import Period, Rota, Shift
from shiftproof.report import render_by_line
from shiftproof.roster.brief import Brief, Slot
from shiftproof.weeks import name_of_day


def _with_day(entry: Shift | Slot, starts_on: date) -> dict[str, object]:
    first, *others = entry.model_dump().items()
    return dict([first, ("day", name_of_day(starts_on)), *others])


def _with_days(period: Period | None) -> dict[str, object] | None:
    if period is None:
        return None
    return {
        "start": period.start,
        "start_day": name_of_day(period.start),
        "end": period.end,
        "end_day": name_of_day(period.end),
    }


# The id is left out of both, because in a set it is the id of the case.
def rota_shown(rota: Rota) -> str:
    shifts = tuple(_with_day(each, rota.business_date(each)) for each in rota.shifts)
    days = {"period": _with_days(rota.period), "shifts": shifts}
    return render_by_line(rota.model_dump(exclude={"id"}) | days)


def brief_shown(brief: Brief) -> str:
    slots = tuple(_with_day(each, brief.date_of(each)) for each in brief.slots)
    days = {"period": _with_days(brief.period), "slots": slots}
    return render_by_line(brief.model_dump(exclude={"id"}) | days)
