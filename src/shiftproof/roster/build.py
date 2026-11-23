"""Takes the shifts of generated weeks away from the employees who had them."""

from datetime import date
from operator import attrgetter
from random import Random

from shiftproof.cases.draws import pick, shuffled
from shiftproof.cases.generate import generate_rota
from shiftproof.cases.limits import limits_for
from shiftproof.cases.spec import RotaSpec
from shiftproof.checker import check_rota
from shiftproof.model import Period, Rota
from shiftproof.roster.brief import Assignment, Brief, Slot
from shiftproof.roster.key import Band, RosterCase, RosterKeyEntry, band_of

WEEK = Period(start=date(2026, 11, 2), end=date(2026, 11, 8))
BASE_SEEDS = range(10**9)
TEAM_SIZES = range(4, 9)
AGED_17 = 2
MOST_SLOTS = 40
# The rarest band takes about 12 tries, so a search that fails 200 times has another
# cause and should stop.
WEEKS_TO_TRY = 200


class NoWeekError(Exception):
    """No week was drawn that is as full as wanted."""


class UnlawfulReferenceError(Exception):
    """The checker finds something in a generated week, so one of the two is wrong."""


def _draw_week(random: Random) -> Rota:
    team = pick(TEAM_SIZES, random)
    rota = generate_rota(
        RotaSpec(
            seed=pick(BASE_SEEDS, random),
            # Every other young worker is 16 and is taken out below.
            employees=team + AGED_17,
            young_workers=2 * AGED_17,
            weeks=1,
            first_monday=WEEK.start,
        )
    )
    kept = tuple(each for each in rota.employees if limits_for(each, WEEK.start))
    ids = {each.id for each in kept}
    shifts = tuple(each for each in rota.shifts if each.employee_id in ids)
    return rota.model_copy(update={"employees": kept, "shifts": shifts})


def _is_wanted(rota: Rota, band: Band) -> bool:
    slots = len(rota.shifts)
    return slots <= MOST_SLOTS and band_of(slots, len(rota.employees)) is band


def _find(case_id: str, band: Band, random: Random) -> Rota:
    for _ in range(WEEKS_TO_TRY):
        rota = _draw_week(random)
        if _is_wanted(rota, band):
            return rota
    raise NoWeekError(f"{case_id}: none of {WEEKS_TO_TRY} weeks falls in band {band}")


def _renamed(rota: Rota, random: Random) -> Rota:
    """The new ids and the new order say nothing about who had which shift."""
    team = shuffled(rota.employees, random)
    ids = {each.id: f"e{number:02}" for number, each in enumerate(team, start=1)}
    employees = tuple(each.model_copy(update={"id": ids[each.id]}) for each in team)
    shifts = tuple(
        shift.model_copy(update={"employee_id": ids[shift.employee_id]})
        # Shifts that start together stay in the order of the shuffle.
        for shift in sorted(shuffled(rota.shifts, random), key=attrgetter("start"))
    )
    return rota.model_copy(update={"employees": employees, "shifts": shifts})


def _without_shifts(case_id: str, rota: Rota) -> RosterCase:
    shifts = {f"s{number:02}": each for number, each in enumerate(rota.shifts, start=1)}
    slots = (
        Slot(id=slot_id, start=shift.start, end=shift.end)
        for slot_id, shift in shifts.items()
    )
    reference = (
        Assignment(
            slot=slot_id,
            employee_id=shift.employee_id,
            unpaid_break_minutes=shift.unpaid_break_minutes,
        )
        for slot_id, shift in shifts.items()
    )
    brief = Brief(
        id=case_id,
        timezone=rota.timezone,
        period=WEEK,
        employees=rota.employees,
        slots=tuple(slots),
    )
    key = RosterKeyEntry(
        id=case_id,
        band=band_of(len(shifts), len(rota.employees)),
        employees=len(rota.employees),
        slots=len(shifts),
        reference=tuple(reference),
    )
    return RosterCase(brief, key)


def _require_lawful(case: RosterCase) -> RosterCase:
    findings = check_rota(case.brief.filled_by(case.key.reference)).findings
    if findings:
        first = findings[0]
        raise UnlawfulReferenceError(
            f"{case.id}: the checker finds {first.severity} {first.employee_id} "
            f"{first.business_date} {first.rule_id} in the generated week"
        )
    return case


def _build_case(case_id: str, band: Band, random: Random) -> RosterCase:
    rota = _renamed(_find(case_id, band, random), random)
    return _require_lawful(_without_shifts(case_id, rota))


def build_rosters(seed: int, copies: int) -> tuple[RosterCase, ...]:
    """Each copy has one case for every band."""
    random = Random(seed)
    order = shuffled([*Band] * copies, random)
    return tuple(
        _build_case(f"roster-{number:03}", band, random)
        for number, band in enumerate(order, start=1)
    )
