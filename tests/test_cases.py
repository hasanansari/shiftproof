import json
from collections import Counter
from collections.abc import Iterator
from datetime import date, datetime, time, timedelta
from functools import cache
from itertools import pairwise
from operator import attrgetter
from pathlib import Path
from random import Random
from typing import NamedTuple

import pytest
from typer.testing import CliRunner, Result

from shiftproof.cases.build import (
    Case,
    DisagreementError,
    NoTargetError,
    build_cases,
    mutate,
)
from shiftproof.cases.generate import generate_rota
from shiftproof.cases.limits import (
    ADULT,
    ADULT_AGE,
    YOUNG,
    YOUNG_AGE,
    YOUNG_LONGEST_DAY,
    YOUNG_LONGEST_WEEK,
    Limits,
    limits_for,
)
from shiftproof.cases.mutations import (
    AT_A_LIMIT,
    LAWFUL_SEVEN_DAYS,
    VIOLATIONS,
    Expectation,
    Family,
    Mutation,
)
from shiftproof.cases.spec import RotaSpec
from shiftproof.cases.targets import (
    Margin,
    Target,
    breaks_traded,
    days_made_longer,
    days_off_filled,
)
from shiftproof.checker import check_rota
from shiftproof.cli import app
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.schema import BreakTier, RestOption
from shiftproof.model import Jurisdiction, Period, Rota, Severity, Shift
from shiftproof.report import render_rota, summarise_cases
from tests.builders import (
    AGED_16,
    AGED_17,
    CHILD,
    LONDON,
    TURNS_18_ON_3_NOV,
    Span,
    worked,
    worker,
)

SPEC = RotaSpec(
    seed=1, employees=6, weeks=2, first_monday=date(2026, 11, 2), young_workers=2
)
MINUTE = timedelta(minutes=1)
HOUR = timedelta(hours=1)

FIRST_MONDAYS = [
    date(2026, 11, 2),
    date(2026, 10, 19),  # The clocks go back on the Sunday of this week.
    date(2027, 3, 22),  # They go forward on the Sunday of this one.
]
# The rotas of these seeds have a target for every mutation. In the rota of seed 703 no
# day of the 17-year-old can be made longer.
SEEDS, SEED_WITHOUT_TARGET = (19, 23, 25, 29, 121), 703
# This one has no break of 19 or 29 minutes that could be traded.
SEED_WITHOUT_SHORT_BREAK = 42
BASES = [
    generate_rota(SPEC.model_copy(update={"seed": seed, "first_monday": monday}))
    for monday in FIRST_MONDAYS
    for seed in SEEDS
]
AGED_16_ID, AGED_17_ID = "e01", "e02"
GOLDEN_KEY = Path(__file__).parent / "golden" / "cases_seed_1_key.json"

MUTATIONS = (*VIOLATIONS, *AT_A_LIMIT, LAWFUL_SEVEN_DAYS)
with_every_mutation = pytest.mark.parametrize(
    "mutation", [pytest.param(m, id=f"{m.family} {m.margin}") for m in MUTATIONS]
)
# Every other rule is aimed at with these three.
MARGINS = [Margin.CLEAR, Margin.JUST_UNDER, Margin.JUST_ENOUGH]
with_every_margin = pytest.mark.parametrize("margin", MARGINS)


def break_tier(limits: Limits) -> BreakTier:
    return BreakTier(
        working_time_over_minutes=limits.longest_work_without_break // MINUTE,
        break_minutes=limits.break_minutes,
    )


def rest_in_a_week(limits: Limits) -> RestOption:
    hours = limits.weekly_rest // timedelta(hours=1)
    return RestOption(rest_periods=1, rest_hours=hours, period_days=7)


def test_limits_agree_with_the_configuration() -> None:
    rota = generate_rota(SPEC)
    first_day = min(map(rota.business_date, rota.shifts))
    config = load_jurisdiction(Jurisdiction.GB, first_day)

    rest = config.daily_rest.parameters
    assert ADULT.daily_rest == timedelta(hours=rest.adult_min_hours)
    assert YOUNG.daily_rest == timedelta(hours=rest.young_min_hours)

    assert config.breaks.parameters.adult == (break_tier(ADULT),)
    assert config.breaks.parameters.young == (break_tier(YOUNG),)

    # The other options need an employee with fortnightly rest, and no case has one.
    assert rest_in_a_week(ADULT) in config.weekly_rest.parameters.adult
    assert config.weekly_rest.parameters.young == (rest_in_a_week(YOUNG),)

    hours = config.young_worker_hours.parameters
    assert timedelta(hours=hours.max_hours_per_day) == YOUNG_LONGEST_DAY
    assert timedelta(hours=hours.max_hours_per_week) == YOUNG_LONGEST_WEEK

    assert config.young_worker_under_age.parameters.age == ADULT_AGE
    # A finding at exactly the minimum age needs review and has no known answer.
    assert config.minimum_working_age.parameters.age < YOUNG_AGE < ADULT_AGE


@pytest.mark.parametrize(
    ("born", "day", "limits"),
    [
        pytest.param(CHILD, 2, None, id="14"),
        pytest.param(AGED_16, 2, None, id="16"),
        pytest.param(AGED_17, 2, YOUNG, id="17"),
        pytest.param(TURNS_18_ON_3_NOV, 2, YOUNG, id="day before turning 18"),
        pytest.param(TURNS_18_ON_3_NOV, 3, ADULT, id="18th birthday"),
    ],
)
def test_limits_follow_the_age_on_the_day(
    born: date, day: int, limits: Limits | None
) -> None:
    assert limits_for(worker(born), date(2026, 11, day)) == limits


class Change(NamedTuple):
    """What a mutation did, worked out from the two rotas alone."""

    base: Rota
    mutated: Rota
    removed: list[Shift]
    added: list[Shift]

    def employee_id(self) -> str:
        """Whom it is aimed at. After a trade of breaks, who got the shorter one."""
        return self.added[0].employee_id

    def own_shifts(self) -> list[Shift]:
        own = (s for s in self.mutated.shifts if s.employee_id == self.employee_id())
        return sorted(own, key=attrgetter("start"))


def by_break(shifts: set[Shift]) -> list[Shift]:
    return sorted(shifts, key=attrgetter("unpaid_break_minutes"))


@cache
def every_change(mutation: Mutation) -> list[Change]:
    changes = [
        Change(
            base,
            mutated,
            removed=by_break({*base.shifts} - {*mutated.shifts})[::-1],
            added=by_break({*mutated.shifts} - {*base.shifts}),
        )
        for number, base in enumerate(BASES)
        for target in mutation.targets(base, Random(number))
        for mutated in [mutation.apply(base, target).rota]
    ]
    assert changes
    return changes


def mutation_of(family: Family, margin: Margin) -> Mutation:
    (found,) = (m for m in MUTATIONS if (m.family, m.margin) == (family, margin))
    return found


def changes_of(family: Family, margin: Margin) -> list[Change]:
    return every_change(mutation_of(family, margin))


def local_date(moment: datetime) -> date:
    return moment.astimezone(LONDON).date()


def midnight(day: date) -> datetime:
    return datetime.combine(day, time(), LONDON)


def working_time(shift: Shift) -> timedelta:
    return shift.end - shift.start - shift.unpaid_break_minutes * MINUTE


def gap_before(shift: Shift, change: Change) -> timedelta:
    ends = [other.end for other in change.own_shifts() if other.start < shift.start]
    return shift.start - max(ends)


def longest_rest_touching(monday: date, change: Change) -> timedelta:
    own, period = change.own_shifts(), change.base.period
    assert period is not None
    ends = [midnight(period.start), *(shift.end for shift in own)]
    after_period = midnight(period.end + timedelta(days=1))
    starts = [*(shift.start for shift in own), after_period]
    return max(
        start - end
        for end, start in zip(ends, starts, strict=True)
        if start > midnight(monday) and end < midnight(monday + timedelta(days=7))
    )


@with_every_mutation
def test_a_change_touches_one_or_two_shifts(mutation: Mutation) -> None:
    touched = {Family.BREAKS: (2, 2), Family.WEEKLY_REST: (0, 2)}
    counts = touched.get(mutation.family, (1, 1))
    for change in every_change(mutation):
        assert (len(change.removed), len(change.added)) == counts
        base, mutated = change.base, change.mutated
        assert (mutated.id, mutated.period) == (base.id, base.period)
        assert (mutated.timezone, mutated.employees) == (base.timezone, base.employees)


@with_every_mutation
def test_sixteen_year_old_is_never_touched(mutation: Mutation) -> None:
    changed = {s.employee_id for change in every_change(mutation) for s in change.added}
    assert AGED_16_ID in {shift.employee_id for shift in BASES[0].shifts}
    assert AGED_16_ID not in changed


@with_every_mutation
def test_changed_shifts_stay_in_the_daytime(mutation: Mutation) -> None:
    for change in every_change(mutation):
        for shift in change.added:
            start, end = shift.start.astimezone(LONDON), shift.end.astimezone(LONDON)
            assert start.date() == end.date()
            assert time(6) <= start.time() < end.time() <= time(22)


@with_every_mutation
def test_changed_shifts_are_no_longer_than_generated_ones(mutation: Mutation) -> None:
    for change in every_change(mutation):
        for shift in change.added:
            assert 3 * HOUR <= working_time(shift) <= 9.5 * HOUR
            assert 0 <= shift.unpaid_break_minutes <= 45


@with_every_mutation
def test_changed_shifts_carry_the_offset_of_their_date(mutation: Mutation) -> None:
    for change in every_change(mutation):
        for shift in change.added:
            for moment in (shift.start, shift.end):
                local_offset = moment.astimezone(LONDON).utcoffset()
                assert moment.utcoffset() == local_offset


@with_every_mutation
def test_shifts_keep_the_order_of_a_generated_rota(mutation: Mutation) -> None:
    def in_order(rota: Rota) -> bool:
        keys = [(shift.employee_id, shift.start) for shift in rota.shifts]
        return keys == sorted(keys)

    assert all(map(in_order, BASES))
    assert all(in_order(change.mutated) for change in every_change(mutation))


def minutes_past_the_limit(change: Change) -> int:
    """How far the changed shift goes past the limit that the mutation is aimed at."""
    old, new = change.removed[0], change.added[0]
    is_young = change.employee_id() == AGED_17_ID
    if new.unpaid_break_minutes != old.unpaid_break_minutes:
        return (30 if is_young else 20) - new.unpaid_break_minutes
    if new.start != old.start:
        return ((12 if is_young else 11) * HOUR - gap_before(new, change)) // MINUTE
    return (working_time(new) - 8 * HOUR) // MINUTE


@pytest.mark.parametrize(
    ("family", "clear"),
    [
        pytest.param(Family.DAILY_REST, range(60, 241), id="gap"),
        pytest.param(Family.BREAKS, range(5, 31), id="break"),
        pytest.param(Family.YOUNG_HOURS, range(15, 91), id="long day"),
    ],
)
def test_distance_from_the_limit(family: Family, clear: range) -> None:
    missed_by = {
        margin: {
            minutes_past_the_limit(change) for change in changes_of(family, margin)
        }
        for margin in MARGINS
    }
    assert missed_by[Margin.JUST_ENOUGH] == {0}
    assert missed_by[Margin.JUST_UNDER] == {1}
    # A single value would be enough to recognise the clear cases by.
    assert len(missed_by[Margin.CLEAR]) > 5
    assert missed_by[Margin.CLEAR] <= {*clear}


@with_every_margin
def test_moved_shift_starts_earlier_and_keeps_its_length(margin: Margin) -> None:
    changes = changes_of(Family.DAILY_REST, margin)
    assert {AGED_17_ID, "e03"} <= {change.employee_id() for change in changes}
    for change in changes:
        (old,), (new,) = change.removed, change.added
        assert local_date(new.start) == local_date(old.start)
        assert new.start < old.start
        assert new.end - new.start == old.end - old.start
        assert new.unpaid_break_minutes == old.unpaid_break_minutes


@with_every_margin
def test_shorter_break_was_needed(margin: Margin) -> None:
    changes = changes_of(Family.BREAKS, margin)
    assert {AGED_17_ID, "e03"} <= {change.employee_id() for change in changes}
    for change in changes:
        old, new = change.removed[0], change.added[0]
        is_young = change.employee_id() == AGED_17_ID
        assert (new.start, new.end) == (old.start, old.end)
        assert 0 <= new.unpaid_break_minutes < old.unpaid_break_minutes
        assert working_time(new) > (4.5 if is_young else 6) * HOUR


@with_every_margin
def test_the_short_break_comes_from_another_shift(margin: Margin) -> None:
    for change in changes_of(Family.BREAKS, margin):
        (cut, given), (short, long) = change.removed, change.added
        assert (long.employee_id, long.start) == (given.employee_id, given.start)
        assert long.end == given.end
        assert short.unpaid_break_minutes == given.unpaid_break_minutes
        assert long.unpaid_break_minutes == cut.unpaid_break_minutes
        # An unneeded break of a 17-year-old is never longer than 30 minutes.
        is_young, work = long.employee_id == AGED_17_ID, working_time(long)
        needed_from, most = (4.5 * HOUR, 30) if is_young else (6 * HOUR, 45)
        assert work > needed_from or long.unpaid_break_minutes <= most


@with_every_margin
def test_longer_day_leaves_the_week_within_40_hours(margin: Margin) -> None:
    for change in changes_of(Family.YOUNG_HOURS, margin):
        (old,), (new,) = change.removed, change.added
        assert change.employee_id() == AGED_17_ID
        assert new.start == old.start
        assert new.end > old.end
        assert new.unpaid_break_minutes == old.unpaid_break_minutes
        in_week = [
            shift
            for shift in change.own_shifts()
            if shift.start.isocalendar()[:2] == new.start.isocalendar()[:2]
        ]
        assert sum(map(working_time, in_week), timedelta()) <= 40 * HOUR


FILLED_WEEKS = [
    mutation for mutation in MUTATIONS if mutation.find_targets is days_off_filled
]


def monday_of_added(change: Change) -> date:
    first_added = local_date(change.added[0].start)
    return first_added - timedelta(days=first_added.weekday())


@pytest.mark.parametrize("mutation", FILLED_WEEKS, ids=lambda mutation: mutation.margin)
def test_filled_week_has_seven_working_days(mutation: Mutation) -> None:
    changes = every_change(mutation)
    assert {AGED_17_ID, "e03"} <= {change.employee_id() for change in changes}
    for change in changes:
        own, monday = change.own_shifts(), monday_of_added(change)
        week = {monday + timedelta(days=n) for n in range(7)}
        assert week <= {local_date(shift.start) for shift in own}
        # The added shifts keep the daily rest on both sides.
        is_young = change.employee_id() == AGED_17_ID
        daily = 12 * HOUR if is_young else 11 * HOUR
        assert all(b.start - a.end >= daily for a, b in pairwise(own))
        if is_young:
            assert all(working_time(shift) <= 8 * HOUR for shift in change.added)


def test_filled_week_has_no_long_rest_or_a_lawful_one_beside_it() -> None:
    for change in changes_of(Family.WEEKLY_REST, Margin.CLEAR):
        required = 48 * HOUR if change.employee_id() == AGED_17_ID else 24 * HOUR
        assert longest_rest_touching(monday_of_added(change), change) < required
    for change in changes_of(Family.WEEKLY_REST, Margin.PLENTY):
        # An adult's 24 hours may have to come on top of 11 hours of daily rest.
        assert longest_rest_touching(monday_of_added(change), change) >= 48 * HOUR


def traded(margin: Margin, long: Span, short: Span, short_break: int) -> list[Target]:
    """One adult has a break of 45 minutes in one shift and a shorter one in another."""
    shifts = [*worked(long, unpaid=45), *worked(short, unpaid=short_break)]
    rota = Rota(id="r1", employees=(worker(),), shifts=tuple(shifts))
    return list(breaks_traded(rota, margin, Random(0)))


@pytest.mark.parametrize(
    ("ends_at", "targets"),
    [
        pytest.param("15:19", 0, id="6h of work with the shorter break"),
        pytest.param("15:20", 1, id="a minute more, so a break is needed"),
        pytest.param("18:49", 1, id="9h30 of work, the longest that is generated"),
        pytest.param("18:50", 0, id="a minute more than that"),
    ],
)
def test_the_shift_that_gets_the_short_break_has_to_need_a_longer_one(
    ends_at: str, targets: int
) -> None:
    long = ("2026-11-02T09:00", f"2026-11-02T{ends_at}")
    short = ("2026-11-04T09:00", "2026-11-04T13:00")
    assert len(traded(Margin.JUST_UNDER, long, short, 19)) == targets


@pytest.mark.parametrize(
    ("ends_at", "targets"),
    [
        pytest.param("12:44", 0, id="less than 3h of work, which is never generated"),
        pytest.param("12:45", 1, id="3h of work with the longer break"),
    ],
)
def test_the_shift_that_gives_its_break_stays_one_that_is_generated(
    ends_at: str, targets: int
) -> None:
    long = ("2026-11-02T09:00", "2026-11-02T17:00")
    short = ("2026-11-04T09:00", f"2026-11-04T{ends_at}")
    assert len(traded(Margin.JUST_UNDER, long, short, 19)) == targets


@pytest.mark.parametrize(
    ("margin", "short_break", "targets"),
    [
        pytest.param(Margin.CLEAR, 15, 1, id="15 minutes are clearly too short"),
        pytest.param(Margin.CLEAR, 16, 0, id="16 are not"),
        pytest.param(Margin.JUST_ENOUGH, 20, 1, id="20 are just enough"),
        pytest.param(Margin.JUST_ENOUGH, 21, 0, id="21 are more"),
    ],
)
def test_the_margin_decides_which_breaks_can_be_traded(
    margin: Margin, short_break: int, targets: int
) -> None:
    long = ("2026-11-02T09:00", "2026-11-02T17:00")
    short = ("2026-11-04T09:00", "2026-11-04T13:00")
    assert len(traded(margin, long, short, short_break)) == targets


@pytest.mark.parametrize(
    ("friday_ends_at", "targets"),
    [
        pytest.param("17:30", 1, id="40 hours"),
        pytest.param("17:31", 0, id="a minute more"),
    ],
)
def test_day_is_not_made_longer_when_the_week_would_pass_its_limit(
    friday_ends_at: str, targets: int
) -> None:
    # Monday can grow from 4 to 8 hours. The other days are at 8 hours or over.
    ends = ["17:30", "17:30", "17:30", friday_ends_at]
    long_days = [
        (f"2026-11-0{day}T09:00", f"2026-11-0{day}T{end}")
        for day, end in enumerate(ends, start=3)
    ]
    shifts = worked(("2026-11-02T09:00", "2026-11-02T13:30"), *long_days, unpaid=30)
    rota = Rota(id="r1", employees=(worker(AGED_17),), shifts=shifts)
    found = list(days_made_longer(rota, Margin.JUST_ENOUGH, Random(0)))
    assert len(found) == targets


@pytest.mark.parametrize(
    ("monday_ends_at", "targets"),
    [
        pytest.param("14:00", 0, id="24 hours off until Tuesday"),
        pytest.param("14:01", 1, id="a minute less"),
    ],
)
def test_filled_week_must_leave_less_than_a_weekly_rest(
    monday_ends_at: str, targets: int
) -> None:
    shifts = worked(
        ("2026-11-02T10:00", f"2026-11-02T{monday_ends_at}"),
        ("2026-11-03T14:00", "2026-11-03T18:00"),
        ("2026-11-04T10:00", "2026-11-04T16:00"),
        ("2026-11-05T10:00", "2026-11-05T16:00"),
        ("2026-11-06T10:00", "2026-11-06T16:00"),
    )
    week = Period(start=date(2026, 11, 2), end=date(2026, 11, 8))
    rota = Rota(id="r1", period=week, employees=(worker(),), shifts=shifts)
    assert len(list(days_off_filled(rota, Margin.CLEAR, Random(0)))) == targets


@pytest.mark.parametrize("born", [date(1990, 1, 1), AGED_17], ids=["adult", "17"])
@pytest.mark.parametrize(
    ("sunday_ends_at", "targets"),
    [
        pytest.param("10:00", 1, id="48 hours off until Tuesday"),
        pytest.param("10:01", 0, id="a minute less"),
    ],
)
def test_lawful_filled_week_needs_48_hours_at_any_age(
    born: date, sunday_ends_at: str, targets: int
) -> None:
    # Thursday and Friday are off, and so is the Monday after.
    shifts = worked(
        *((f"2026-11-0{day}T07:00", f"2026-11-0{day}T10:00") for day in (2, 3, 4, 7)),
        ("2026-11-08T07:00", f"2026-11-08T{sunday_ends_at}"),
        ("2026-11-10T10:00", "2026-11-10T13:00"),
    )
    weeks = Period(start=date(2026, 11, 2), end=date(2026, 11, 15))
    rota = Rota(id="r1", period=weeks, employees=(worker(born),), shifts=shifts)
    assert len(list(days_off_filled(rota, Margin.PLENTY, Random(0)))) == targets


def test_week_cannot_be_filled_without_a_declared_period() -> None:
    rota = BASES[0].model_copy(update={"period": None})
    with pytest.raises(ValueError, match="declares no period"):
        list(days_off_filled(rota, Margin.CLEAR, Random(0)))


Answer = list[tuple[str, str, str, date]]


def found_in(rota: Rota) -> Answer:
    return [
        (f.rule_id, f.severity, f.employee_id, f.business_date)
        for f in check_rota(rota).findings
    ]


def in_tuples(answer: tuple[Expectation, ...]) -> Answer:
    return [
        (each.rule_id, each.severity, each.employee_id, each.business_date)
        for each in answer
    ]


@with_every_mutation
def test_checker_returns_exactly_the_answer(mutation: Mutation) -> None:
    for number, base in enumerate(BASES):
        mutated = mutate(base, mutation, Random(number))
        assert found_in(mutated.rota) == in_tuples(mutated.answer)
        severities = ["VIOLATION"] if mutation in VIOLATIONS else []
        assert [each.severity for each in mutated.answer] == severities


class Fixed(Random):
    """Starts at a chosen place in the list of targets."""

    def __init__(self, drawn: float) -> None:
        super().__init__(0)
        self.drawn = drawn

    def random(self) -> float:
        return self.drawn


def fake(margin: Margin, *targets: Target) -> Mutation:
    def find(_: Rota, __: Margin, ___: Random) -> Iterator[Target]:
        return iter(targets)

    return Mutation(Family.BREAKS, margin, find, needs="nothing")


def without_break(employee_id: str, longer_by: timedelta = 0 * HOUR) -> Target:
    """Someone's first shift over 6 hours in the first base rota, without its break."""
    shift = next(
        shift
        for shift in BASES[0].shifts
        if shift.employee_id == employee_id and shift.end - shift.start > 6 * HOUR
    )
    update = {"unpaid_break_minutes": 0, "end": shift.end + longer_by}
    changed = shift.model_copy(update=update)
    return Target((shift,), (changed,), local_date(shift.start))


RIGHT = without_break("e03")
RIGHT_TOO = without_break("e04")
# Without the break and with two hours more it is also too long a day at 17.
BREAKS_ANOTHER_RULE = without_break(AGED_17_ID, longer_by=2 * HOUR)


@pytest.mark.parametrize(
    ("wrong", "answers"),
    [
        pytest.param(
            fake(Margin.CLEAR, RIGHT._replace(finding_date=date(2026, 11, 30))),
            "expects VIOLATION e03 2026-11-30 breaks, "
            f"the checker returns VIOLATION e03 {RIGHT.finding_date} breaks",
            id="wrong date",
        ),
        pytest.param(
            fake(Margin.CLEAR, without_break(AGED_16_ID)),
            "expects VIOLATION e01 .* breaks, "
            "the checker returns NEEDS_REVIEW e01 .* breaks",
            id="wrong severity",
        ),
        pytest.param(
            fake(Margin.CLEAR, RIGHT._replace(replacements=RIGHT.replaced)),
            "expects VIOLATION e03 .* breaks, the checker returns no finding",
            id="no change",
        ),
        pytest.param(
            fake(Margin.JUST_ENOUGH, RIGHT),
            "expects no finding, the checker returns VIOLATION e03 .* breaks",
            id="finding where none is expected",
        ),
    ],
)
def test_disagreement_with_the_rule_is_an_error(wrong: Mutation, answers: str) -> None:
    where = f"{BASES[0].id}, breaks {wrong.margin}: the mutation "
    with pytest.raises(DisagreementError, match=where + answers):
        mutate(BASES[0], wrong, Random(0))


@pytest.mark.parametrize(
    ("drawn", "used"),
    [
        pytest.param(0.0, RIGHT, id="start at the first"),
        pytest.param(0.5, RIGHT_TOO, id="skip the second"),
        pytest.param(0.9, RIGHT_TOO, id="start at the last"),
    ],
)
def test_target_that_breaks_another_rule_is_skipped(drawn: float, used: Target) -> None:
    mutation = fake(Margin.CLEAR, RIGHT, BREAKS_ANOTHER_RULE, RIGHT_TOO)
    assert len(found_in(mutation.apply(BASES[0], BREAKS_ANOTHER_RULE).rota)) == 2
    mutated = mutate(BASES[0], mutation, Fixed(drawn))
    assert mutated == mutation.apply(BASES[0], used)


def test_search_goes_on_from_the_top_after_the_last_target() -> None:
    mutation = fake(Margin.CLEAR, RIGHT, RIGHT_TOO, BREAKS_ANOTHER_RULE)
    mutated = mutate(BASES[0], mutation, Fixed(0.9))
    assert mutated == mutation.apply(BASES[0], RIGHT)


def test_error_when_every_target_breaks_another_rule() -> None:
    rota = generate_rota(SPEC.model_copy(update={"seed": SEED_WITHOUT_TARGET}))
    mutation = mutation_of(Family.YOUNG_HOURS, Margin.CLEAR)
    count = len(mutation.targets(rota, Random(0)))
    assert count > 0
    with pytest.raises(NoTargetError, match=f"none of {count} targets"):
        mutate(rota, mutation, Random(0))


@with_every_margin
@pytest.mark.parametrize("young_workers", [0, 1])
def test_error_when_nobody_is_seventeen(margin: Margin, young_workers: int) -> None:
    rota = generate_rota(SPEC.model_copy(update={"young_workers": young_workers}))
    mutation = mutation_of(Family.YOUNG_HOURS, margin)
    with pytest.raises(NoTargetError, match=r"none of 0 targets .* a 17-year-old"):
        mutate(rota, mutation, Random(0))


@pytest.fixture(scope="module", params=[1, 2, 3], ids=lambda seed: f"seed {seed}")
def cases(request: pytest.FixtureRequest) -> tuple[Case, ...]:
    return build_cases(request.param, copies=2)


def test_every_answer_is_what_the_checker_returns(cases: tuple[Case, ...]) -> None:
    for case in cases:
        assert found_in(case.rota) == in_tuples(case.answer)


def test_each_copy_has_one_clean_case_and_every_violation(
    cases: tuple[Case, ...],
) -> None:
    kinds = Counter((case.family, case.margin) for case in cases if case.answer)
    assert kinds == {(m.family, m.margin): 2 for m in VIOLATIONS}
    assert len(cases) == 2 * 11
    assert sum(case.family is None for case in cases) == 2


def test_a_lawful_week_of_seven_days_can_replace_any_case_at_a_limit() -> None:
    clean, week = (None, None), (Family.WEEKLY_REST, Margin.PLENTY)
    at_a_limit = {(mutation.family, mutation.margin) for mutation in AT_A_LIMIT}
    replaced = set()
    for seed in range(12):
        cases = build_cases(seed, copies=1)
        kinds = {(case.family, case.margin) for case in cases if not case.answer}
        missing = at_a_limit - kinds
        assert kinds - at_a_limit == ({clean, week} if missing else {clean})
        assert len(kinds) == 4
        replaced |= missing
    assert replaced == at_a_limit


def test_no_two_cases_share_a_base_rota(cases: tuple[Case, ...]) -> None:
    # A change touches one employee, so cases with one base would share the others.
    first_shifts = [
        frozenset(s for s in case.rota.shifts if s.employee_id == AGED_16_ID)
        for case in cases
    ]
    assert len(set(first_shifts)) == len(cases)


def test_nothing_in_a_rota_says_which_kind_of_case_it_is(
    cases: tuple[Case, ...],
) -> None:
    ids = [f"case-{number:03}" for number in range(1, len(cases) + 1)]
    assert [case.id for case in cases] == ids
    assert [case.rota.id for case in cases] == ids

    documents = [json.loads(render_rota(case.rota)) for case in cases]
    assert len({(*document,) for document in documents}) == 1
    for part in ("employees", "shifts"):
        assert len({(*item,) for doc in documents for item in doc[part]}) == 1
    assert len({json.dumps(document["period"]) for document in documents}) == 1
    assert len({json.dumps(document["employees"]) for document in documents}) == 1


def test_order_of_the_kinds_depends_on_the_seed() -> None:
    orders = {
        tuple((case.family, case.margin) for case in build_cases(seed, copies=1))
        for seed in range(4)
    }
    assert len(orders) == 4


def test_same_seed_gives_the_same_cases() -> None:
    assert build_cases(1, copies=1) == build_cases(1, copies=1)
    assert build_cases(1, copies=1) != build_cases(2, copies=1)


def test_another_base_rota_is_drawn_when_one_has_no_target(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    good = SEEDS[-1]
    seeds = (SEED_WITHOUT_TARGET, good)
    monkeypatch.setattr("shiftproof.cases.build.BASE_SEEDS", seeds)
    base = generate_rota(SPEC.model_copy(update={"seed": good}))
    longer_days = [
        case for case in build_cases(1, copies=4) if case.family is Family.YOUNG_HOURS
    ]
    assert len(longer_days) >= 8
    for case in longer_days:
        assert len({*case.rota.shifts} - {*base.shifts}) == 1


def of_the_sixteen_year_old(rota: Rota) -> list[Shift]:
    """No change touches these, so they show which base rota a case comes from."""
    return [shift for shift in rota.shifts if shift.employee_id == AGED_16_ID]


def test_lawful_case_starts_from_a_rota_that_the_drawn_violation_fits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    just_under = mutation_of(Family.BREAKS, Margin.JUST_UNDER)
    without, fitting = (
        generate_rota(SPEC.model_copy(update={"seed": seed}))
        for seed in (SEED_WITHOUT_SHORT_BREAK, SEEDS[0])
    )
    assert just_under.targets(without, Random(0)) == []
    seeds = (SEED_WITHOUT_SHORT_BREAK, SEEDS[0])
    monkeypatch.setattr("shiftproof.cases.build.BASE_SEEDS", seeds)
    monkeypatch.setattr("shiftproof.cases.build.VIOLATIONS_PAST_A_LIMIT", (just_under,))
    cases = build_cases(1, copies=4)
    matched = [
        case.rota
        for case in cases
        if case.family is None or case.margin is Margin.JUST_ENOUGH
    ]
    assert len(matched) > 8
    wanted = of_the_sixteen_year_old(fitting)
    assert all(of_the_sixteen_year_old(rota) == wanted for rota in matched)
    # The other kinds of violation still use the rota that has no such break.
    assert any(of_the_sixteen_year_old(case.rota) != wanted for case in cases)


def test_disagreement_is_not_answered_with_another_base_rota(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    margins = iter([Margin.CLEAR])

    def wrong_once(rota: Rota, _: Margin, random: Random) -> Iterator[Target]:
        margin = next(margins, Margin.JUST_ENOUGH)
        return breaks_traded(rota, margin, random)

    wrong = Mutation(Family.BREAKS, Margin.JUST_ENOUGH, wrong_once, needs="nothing")
    monkeypatch.setattr("shiftproof.cases.build.VIOLATIONS", (wrong,))
    with pytest.raises(DisagreementError, match=r"case-\d{3}, breaks just_enough"):
        build_cases(1, copies=1)


def test_drawing_base_rotas_ends_with_the_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seeds = (SEED_WITHOUT_TARGET,)
    monkeypatch.setattr("shiftproof.cases.build.BASE_SEEDS", seeds)
    with pytest.raises(
        NoTargetError, match=r"case-\d{3}, young_hours .* a 17-year-old"
    ):
        build_cases(1, copies=1)


def test_summary_counts_a_case_that_needs_review_as_neither() -> None:
    review = Expectation(
        rule_id="breaks",
        severity=Severity.NEEDS_REVIEW,
        employee_id=AGED_16_ID,
        business_date=date(2026, 11, 2),
    )
    case = Case(
        id="case-001", family=None, margin=None, answer=(review,), rota=BASES[0]
    )
    assert summarise_cases([case]) == "1 case: 0 with a violation, 0 clean\n"


def run_cases(options: str, out: Path) -> Result:
    return CliRunner().invoke(app, ["cases", *options.split(), "--out", str(out)])


# CI runs this on every supported Python version, so it fails if one of them builds
# other cases from the same seed.
def test_command_writes_the_golden_key(tmp_path: Path) -> None:
    result = run_cases("--seed 1 --copies 1", tmp_path)
    assert result.exit_code == 0
    assert result.stdout == "11 cases: 7 with a violation, 4 clean\n"
    assert (tmp_path / "key.json").read_bytes() == GOLDEN_KEY.read_bytes()


def test_readme_shows_the_real_summary(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    options = "--seed 1 --copies 3"
    result = run_cases(options, tmp_path)
    assert (
        f"shiftproof cases {options} --out suite\n```\n\n```text\n{result.stdout}```\n"
    ) in readme


def test_command_writes_a_file_for_every_case_and_an_entry_in_the_key(
    tmp_path: Path,
) -> None:
    out = tmp_path / "new" / "set"
    assert run_cases("--seed 2 --copies 2", out).exit_code == 0
    assert {path.name for path in out.iterdir()} == {
        "rotas",
        "key.json",
        "manifest.json",
    }

    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    cases = build_cases(2, copies=2)
    assert [entry["id"] for entry in key] == [case.id for case in cases]
    assert {(*entry,) for entry in key} == {("id", "family", "margin", "answer")}
    clean = [entry for entry in key if entry["family"] is None]
    assert [(entry["margin"], entry["answer"]) for entry in clean] == [(None, [])] * 2

    written = {path.name: path.read_text("utf-8") for path in out.glob("rotas/*")}
    assert written == {f"{case.id}.json": render_rota(case.rota) for case in cases}


def test_check_exits_1_for_a_case_with_a_violation_and_0_for_a_clean_one(
    tmp_path: Path,
) -> None:
    run_cases("--seed 1 --copies 1", tmp_path)
    key = json.loads((tmp_path / "key.json").read_text(encoding="utf-8"))
    for entry in key:
        rota_file = tmp_path / "rotas" / f"{entry['id']}.json"
        checked = CliRunner().invoke(app, ["check", str(rota_file)])
        assert checked.exit_code == (1 if entry["answer"] else 0)
        assert (checked.stdout == "no findings\n") == (entry["answer"] == [])


def test_directory_with_something_in_it_is_refused(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").touch()
    result = run_cases("--seed 1 --copies 1", tmp_path)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"{tmp_path} is not empty\n"
    assert [path.name for path in tmp_path.iterdir()] == ["notes.txt"]


def test_file_in_place_of_the_directory_is_refused(tmp_path: Path) -> None:
    in_the_way = tmp_path / "set"
    in_the_way.touch()
    result = run_cases("--seed 1 --copies 1", in_the_way)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"cannot write {in_the_way}: Not a directory\n"


@pytest.mark.parametrize("options", ["--seed -1 --copies 1", "--seed 1 --copies 0"])
def test_impossible_numbers_are_refused(options: str, tmp_path: Path) -> None:
    result = run_cases(options, tmp_path / "set")
    assert (result.exit_code, result.stdout) == (2, "")
    assert "is not in the range" in result.stderr
    assert not (tmp_path / "set").exists()
