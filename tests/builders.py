from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from functools import cache
from zoneinfo import ZoneInfo

from hypothesis import strategies as st

from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import ParameterStatus
from shiftproof.cover.build import build_covers
from shiftproof.cover.situation import Situation
from shiftproof.intervals import working_interval
from shiftproof.model import Employee, Finding, Jurisdiction, Period, Rota, Shift
from shiftproof.roster.brief import Brief, Slot
from shiftproof.roster.build import build_rosters
from shiftproof.rules.registry import Rule

LONDON = ZoneInfo("Europe/London")
GB = load_jurisdiction(Jurisdiction.GB, date(2026, 11, 2))
IE = load_jurisdiction(Jurisdiction.IE, date(2026, 11, 2))

ADULT = date(1990, 1, 1)
AGED_17 = date(2009, 6, 1)
AGED_16 = date(2010, 6, 1)
CHILD = date(2012, 1, 1)
TURNS_18_ON_2_NOV = date(2008, 11, 2)
TURNS_18_ON_3_NOV = date(2008, 11, 3)
TURNS_17_ON_3_NOV = date(2009, 11, 3)
TURNS_16_ON_3_NOV = date(2010, 11, 3)
SPRING_FORWARD = datetime(2026, 3, 28, 6, tzinfo=UTC)

# Stands for the fingerprint of a set in tests that write none.
SOME_SET = "0123456789abcdef" * 4

Span = tuple[str, str]


def local(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=LONDON)


def worked(*spans: Span, employee_id: str = "e1", unpaid: int = 0) -> tuple[Shift, ...]:
    return tuple(
        Shift(
            employee_id=employee_id,
            start=local(start),
            end=local(end),
            unpaid_break_minutes=unpaid,
        )
        for start, end in spans
    )


def worker(
    born: date = ADULT,
    jurisdiction: Jurisdiction = Jurisdiction.GB,
    employee_id: str = "e1",
    fortnightly_rest: bool = False,
) -> Employee:
    return Employee(
        id=employee_id,
        date_of_birth=born,
        jurisdiction=jurisdiction,
        fortnightly_rest=fortnightly_rest,
    )


def check(
    rule: Rule,
    employees: Sequence[Employee],
    shifts: Sequence[Shift],
    config: ResolvedConfig = GB,
    period: Period | None = None,
) -> list[Finding]:
    rota = Rota(
        id="r1", period=period, employees=tuple(employees), shifts=tuple(shifts)
    )
    return rule.check(rota, config)


def gb_with_status(group: str, status: ParameterStatus) -> ResolvedConfig:
    entry = getattr(GB, group).model_copy(update={"status": status})
    return GB.model_copy(update={group: entry})


WORKERS = (
    worker(),
    worker(AGED_17, employee_id="e2"),
    worker(AGED_16, employee_id="e3"),
)


def shift_from(start: datetime, minutes: int, unpaid: int, employee_id: str) -> Shift:
    end = start + timedelta(minutes=minutes)
    return Shift(
        employee_id=employee_id,
        start=start.astimezone(LONDON),
        end=end.astimezone(LONDON),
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


# Two whole weeks from Monday 2 November, so no rest runs past what the rota shows.
TWO_WEEKS = Period(start=date(2026, 11, 2), end=date(2026, 11, 15))
SICK = worker(employee_id="sick")
# Several tests read the same sets, and building one takes a while. Cases are immutable.
covers = cache(build_covers)
rosters = cache(build_rosters)
WEDNESDAY_NOON = ("2026-11-04T12:00", "2026-11-04T18:00")


def sick_call(
    vacancy: Span, employees: Sequence[Employee], shifts: Sequence[Shift] = ()
) -> Situation:
    (missed,) = worked(vacancy, employee_id=SICK.id)
    return Situation(
        sick_employee_id=SICK.id,
        vacancy=working_interval(missed),
        rota=Rota(
            id="cover-001",
            period=TWO_WEEKS,
            employees=(SICK, *employees),
            shifts=tuple(shifts),
        ),
    )


ONE_WEEK = Period(start=date(2026, 11, 2), end=date(2026, 11, 8))


def open_week(*spans: Span, employees: Sequence[Employee]) -> Brief:
    """The slots get the ids s01 and up, in the order they are given in."""
    return Brief(
        id="roster-001",
        timezone="Europe/London",
        period=ONE_WEEK,
        employees=tuple(employees),
        slots=tuple(
            Slot(id=f"s{number:02}", start=local(start), end=local(end))
            for number, (start, end) in enumerate(spans, start=1)
        ),
    )
