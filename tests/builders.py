from collections.abc import Sequence
from datetime import date, datetime
from zoneinfo import ZoneInfo

from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import ParameterStatus
from shiftproof.model import Employee, Finding, Jurisdiction, Rota, Shift
from shiftproof.rules.registry import Rule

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
) -> Employee:
    return Employee(id=employee_id, date_of_birth=born, jurisdiction=jurisdiction)


def check(
    rule: Rule,
    employees: Sequence[Employee],
    shifts: Sequence[Shift],
    config: ResolvedConfig = GB,
) -> list[Finding]:
    rota = Rota(id="r1", employees=tuple(employees), shifts=tuple(shifts))
    return rule.check(rota, config)


def gb_with_status(group: str, status: ParameterStatus) -> ResolvedConfig:
    entry = getattr(GB, group).model_copy(update={"status": status})
    return GB.model_copy(update={group: entry})
