"""Weeks of open slots, and the reference that shows each can be filled lawfully."""

from collections import Counter
from collections.abc import Sequence
from datetime import timedelta
from itertools import chain, groupby
from operator import attrgetter
from pathlib import Path

import pytest
from pydantic import ValidationError

from shiftproof.cases.generate import generate_rota
from shiftproof.cases.spec import RotaSpec
from shiftproof.checker import check_rota
from shiftproof.model import Employee, Rota
from shiftproof.roster.brief import Brief
from shiftproof.roster.build import NoWeekError, UnlawfulReferenceError, build_rosters
from shiftproof.roster.key import Band, RosterCase, band_of, read_roster_key
from shiftproof.set_files import write_roster_files
from shiftproof.workers import age_on
from tests.builders import ONE_WEEK, local, open_week, rosters, worker

# The probes need three copies of the first 40 seeds, so those are used here as well.
SETS = [*((seed, 3) for seed in range(40)), *((seed, 1) for seed in range(40, 100))]


@pytest.fixture(scope="module")
def cases() -> list[RosterCase]:
    return list(chain.from_iterable(rosters(*each) for each in SETS))


def ages(employees: Sequence[Employee]) -> list[int]:
    return [age_on(each.date_of_birth, ONE_WEEK.start) for each in employees]


def test_a_set_has_neutral_ids_and_as_many_cases_of_every_band() -> None:
    built = rosters(1, 3)
    ids = [f"roster-{number:03}" for number in range(1, 10)]
    assert [case.brief.id for case in built] == ids
    assert [case.key.id for case in built] == ids
    bands = [case.key.band for case in built]
    assert Counter(bands) == dict.fromkeys(Band, 3)
    assert bands != [*Band] * 3


def test_every_reference_is_lawful(cases: list[RosterCase]) -> None:
    for case in cases:
        rota = case.brief.filled_by(case.key.reference)
        assert len(rota.shifts) == len(case.brief.slots)
        assert check_rota(rota).findings == ()


def test_nobody_has_two_slots_on_a_day_in_a_reference(cases: list[RosterCase]) -> None:
    for case in cases:
        shifts = case.brief.filled_by(case.key.reference).shifts
        days = [(shift.employee_id, shift.start.date()) for shift in shifts]
        assert len(days) == len({*days})


def test_size_of_a_case(cases: list[RosterCase]) -> None:
    for brief, key in cases:
        assert (key.employees, key.slots) == (len(brief.employees), len(brief.slots))
        assert key.band is band_of(key.slots, key.employees)
    assert {key.employees for _, key in cases} == {4, 5, 6, 7, 8}
    assert max(key.slots for _, key in cases) == 40


def test_a_team_is_adults_and_two_who_are_17(cases: list[RosterCase]) -> None:
    for brief, _ in cases:
        counted = Counter(age >= 18 or age for age in ages(brief.employees))
        assert counted == {17: 2, True: len(brief.employees) - 2}


def test_slots_are_in_order_of_start_and_longer_than_any_break(
    cases: list[RosterCase],
) -> None:
    for brief, _ in cases:
        assert brief.period == ONE_WEEK
        assert [slot.id for slot in brief.slots] == [
            f"s{number:02}" for number in range(1, len(brief.slots) + 1)
        ]
        starts = [slot.start for slot in brief.slots]
        assert starts == sorted(starts)
        shortest = min(slot.interval().length() for slot in brief.slots)
        assert shortest > timedelta(hours=1)


# The generator puts its young workers first. Were that order left in, the ids would say
# who is who and the listing would show who had which of two slots.
def test_ids_do_not_follow_the_generator(cases: list[RosterCase]) -> None:
    places: Counter[int] = Counter()
    for brief, _ in cases:
        assert [each.id for each in brief.employees] == [
            f"e{number:02}" for number in range(1, len(brief.employees) + 1)
        ]
        places.update(
            place for place, age in enumerate(ages(brief.employees)) if age == 17
        )
    # Of 1,080 places, 270 would be the first if all teams had four.
    assert set(places) == set(range(8))
    assert places[0] < 270


def test_slots_that_start_together_are_in_no_order(cases: list[RosterCase]) -> None:
    young_first = []
    for brief, key in cases:
        aged_17 = {
            each.id
            for each, age in zip(brief.employees, ages(brief.employees), strict=True)
            if age == 17
        }
        workers = {each.slot: each.employee_id for each in key.reference}
        for _, group in groupby(brief.slots, key=attrgetter("start")):
            is_young = [workers[slot.id] in aged_17 for slot in group]
            if len({*is_young}) == 2:
                young_first.append(is_young[0])
    assert len(young_first) > 60
    assert 0.35 < sum(young_first) / len(young_first) < 0.65


def files_of(cases: Sequence[RosterCase], directory: Path) -> dict[str, bytes]:
    write_roster_files(cases, directory)
    return {
        path.relative_to(directory).as_posix(): path.read_bytes()
        for path in directory.rglob("*.json")
    }


def test_the_seed_decides_the_files(tmp_path: Path) -> None:
    first = files_of(build_rosters(3, 1), tmp_path / "first")
    again = files_of(build_rosters(3, 1), tmp_path / "again")
    other = files_of(build_rosters(4, 1), tmp_path / "other")
    assert first == again
    assert first.keys() == other.keys()
    assert all(first[name] != other[name] for name in first)


def without_breaks(spec: RotaSpec) -> Rota:
    rota = generate_rota(spec)
    shifts = (
        shift.model_copy(update={"unpaid_break_minutes": 0}) for shift in rota.shifts
    )
    return rota.model_copy(update={"shifts": tuple(shifts)})


def test_a_reference_with_a_finding_stops_the_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("shiftproof.roster.build.generate_rota", without_breaks)
    message = "roster-001: the checker finds VIOLATION e.. 2026-11-0. breaks in the"
    with pytest.raises(UnlawfulReferenceError, match=message):
        build_rosters(1, 1)


def test_a_search_that_finds_nothing_stops(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("shiftproof.roster.build.MOST_SLOTS", 15)
    with pytest.raises(NoWeekError, match="roster-001: none of 200 weeks falls in ban"):
        build_rosters(1, 1)


@pytest.mark.parametrize(
    ("slots", "employees", "band"),
    [
        (16, 4, Band.LOOSE),
        (18, 4, Band.LOOSE),
        (19, 4, Band.NORMAL),
        (20, 4, Band.NORMAL),
        (21, 4, Band.TIGHT),
        (24, 4, Band.TIGHT),
    ],
)
def test_band_is_the_number_of_slots_for_each_employee(
    slots: int, employees: int, band: Band
) -> None:
    assert band_of(slots, employees) is band


BRIEF = open_week(
    ("2026-11-02T09:00", "2026-11-02T10:01"),
    ("2026-11-08T23:00", "2026-11-09T05:00"),
    employees=[worker(employee_id="e01"), worker(employee_id="e02")],
).model_dump()
FIRST, SECOND = BRIEF["slots"]
EARLY = {"start": local("2026-11-01T23:59"), "end": local("2026-11-02T06:00")}


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        pytest.param(
            {"slots": [FIRST | {"end": local("2026-11-02T10:00")}]},
            "slot must be longer than 60 minutes",
            id="slot of an hour",
        ),
        pytest.param(
            {"slots": [FIRST | EARLY]},
            "slot 's01' starts outside the period",
            id="slot before the week",
        ),
        pytest.param(
            {"slots": [FIRST, SECOND | {"id": "s01"}]},
            r"duplicate ids: \['s01'\]",
            id="repeated slot",
        ),
        pytest.param(
            {"employees": [BRIEF["employees"][0]] * 2},
            r"duplicate ids: \['e01'\]",
            id="repeated employee",
        ),
        pytest.param({"slots": []}, "slots\n.*at least 1 item", id="no slots"),
        pytest.param({"employees": []}, "employees\n.*at least 1", id="nobody"),
    ],
)
def test_a_brief_that_cannot_be_filled_is_rejected(
    changes: dict[str, object], message: str
) -> None:
    Brief.model_validate(BRIEF)
    with pytest.raises(ValidationError, match=message):
        Brief.model_validate(BRIEF | changes)


ENTRY = '{"id": "a", "band": "%s", "employees": 4, "slots": 19, "reference": []}'


@pytest.mark.parametrize(
    ("document", "message"),
    [
        pytest.param("[]", "at least 1 item", id="empty"),
        pytest.param(
            f"[{ENTRY % 'normal'}, {ENTRY % 'normal'}]",
            r"duplicate case ids: \['a'\]",
            id="repeated id",
        ),
        pytest.param(
            f"[{ENTRY % 'tight'}]",
            "band tight does not fit 19 slots for 4 employees",
            id="wrong band",
        ),
    ],
)
def test_a_key_that_cannot_be_used_is_rejected(document: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        read_roster_key(document.encode())
