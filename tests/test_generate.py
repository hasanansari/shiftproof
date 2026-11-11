import json
from collections.abc import Iterator
from datetime import UTC, date, datetime, time, timedelta
from itertools import groupby, pairwise
from operator import attrgetter
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError
from typer.testing import CliRunner, Result

from shiftproof.cases.generate import generate_rota
from shiftproof.cases.spec import RotaSpec
from shiftproof.checker import check_rota
from shiftproof.cli import app
from shiftproof.model import Rota, Shift
from shiftproof.report import render_rota
from tests.builders import LONDON

SMALLEST = RotaSpec(seed=0, employees=1, weeks=1, first_monday=date(2026, 11, 2))
LARGE = RotaSpec(
    seed=7, employees=12, weeks=4, first_monday=date(2026, 11, 2), young_workers=5
)
FIRST_MONDAYS = [
    date(2026, 10, 19),  # The clocks go back on the Sunday of this week.
    date(2027, 3, 22),  # They go forward on the Sunday of this one.
    date(2026, 11, 2),
    date(2026, 12, 21),
    date(2028, 2, 28),
]
HOUR = timedelta(hours=1)
GOLDEN = Path(__file__).parent / "golden" / "generated_seed_7.json"
GOLDEN_OPTIONS = "--seed 7 --employees 4 --weeks 1 --young 1"


@st.composite
def specs(draw: st.DrawFn) -> RotaSpec:
    employees = draw(st.integers(1, 12))
    return RotaSpec(
        seed=draw(st.integers(0, 1_000_000)),
        employees=employees,
        weeks=draw(st.integers(1, 8)),
        first_monday=draw(st.sampled_from(FIRST_MONDAYS)),
        young_workers=draw(st.integers(0, employees)),
    )


def shifts_by_employee(rota: Rota) -> dict[str, list[Shift]]:
    ordered = sorted(rota.shifts, key=attrgetter("employee_id", "start"))
    groups = groupby(ordered, key=attrgetter("employee_id"))
    return {employee_id: list(shifts) for employee_id, shifts in groups}


def local_date(moment: datetime) -> date:
    return moment.astimezone(LONDON).date()


def midnight(day: date) -> datetime:
    return datetime.combine(day, time(), LONDON).astimezone(UTC)


def working_time(shift: Shift) -> timedelta:
    return shift.end - shift.start - timedelta(minutes=shift.unpaid_break_minutes)


def weeks_of(spec: RotaSpec) -> Iterator[list[date]]:
    for number in range(spec.weeks):
        monday = spec.first_monday + timedelta(weeks=number)
        yield [monday + timedelta(days=day) for day in range(7)]


def test_young_workers_and_time_zone_have_defaults() -> None:
    assert SMALLEST.young_workers == 0
    assert SMALLEST.timezone == "Europe/London"


@pytest.mark.parametrize(
    "allowed",
    [
        pytest.param({"employees": 50, "weeks": 12}, id="largest"),
        pytest.param({"employees": 3, "young_workers": 3}, id="only young workers"),
        pytest.param({"first_monday": date(2009, 1, 5)}, id="first Monday of 2009"),
    ],
)
def test_limits_are_inclusive(allowed: dict[str, object]) -> None:
    RotaSpec.model_validate(SMALLEST.model_dump() | allowed)


@pytest.mark.parametrize(
    ("changed", "message"),
    [
        pytest.param(
            {"first_monday": date(2026, 11, 3)},
            "must be a Monday, and 2026-11-03 is not",
            id="starts on a Tuesday",
        ),
        pytest.param(
            {"first_monday": date(2008, 12, 29)},
            "must not be before 2009-01-01",
            id="adults not grown up",
        ),
        pytest.param(
            {"employees": 2, "young_workers": 3},
            "3 young workers do not fit among 2 employees",
            id="more young workers than employees",
        ),
        pytest.param({"young_workers": -1}, "greater than or equal to 0", id="young"),
        pytest.param({"employees": 0}, "greater than or equal to 1", id="nobody"),
        pytest.param({"employees": 51}, "less than or equal to 50", id="51 employees"),
        pytest.param({"weeks": 0}, "greater than or equal to 1", id="no weeks"),
        pytest.param({"weeks": 13}, "less than or equal to 12", id="13 weeks"),
        pytest.param({"seed": -7}, "greater than or equal to 0", id="negative seed"),
        pytest.param(
            {"timezone": "Europe/Nowhere"},
            "unknown IANA timezone: 'Europe/Nowhere'",
            id="unknown time zone",
        ),
    ],
)
def test_impossible_spec_is_rejected(changed: dict[str, object], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        RotaSpec.model_validate(SMALLEST.model_dump() | changed)


# 100 rotas of up to 12 people and 8 weeks take about 2 seconds, which keeps the suite
# quick enough to run before every commit. The time for one rota varies too much for the
# default deadline.
@settings(max_examples=100, deadline=None)
@given(spec=specs(), exact_share=st.sampled_from([0.0, 0.1, 0.5, 0.9]))
def test_generated_rota_has_no_findings(spec: RotaSpec, exact_share: float) -> None:
    # With higher shares most of a rota sits exactly at its limits.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("shiftproof.cases.shifts.EXACT_SHARE", exact_share)
        patch.setattr("shiftproof.cases.shifts.EXACT_REST_SHARE", exact_share)
        rota = generate_rota(spec)
    assert check_rota(rota).findings == ()


@pytest.mark.parametrize("timezone", ["America/New_York", "Australia/Lord_Howe"])
def test_rota_in_another_time_zone_has_no_findings(timezone: str) -> None:
    spec = LARGE.model_copy(update={"timezone": timezone, "weeks": 12})
    assert check_rota(generate_rota(spec)).findings == ()


# The tests from here on work the promises out for themselves and call no rule, so a
# misreading in the rules cannot hide a mistake in the generator.
def young_ids(spec: RotaSpec) -> set[str]:
    return {f"e{number:02}" for number in range(1, spec.young_workers + 1)}


def in_week(shifts_of_one: list[Shift], week: list[date]) -> list[Shift]:
    return [shift for shift in shifts_of_one if local_date(shift.start) in week]


@given(spec=specs())
def test_each_day_has_one_shift_inside_the_day_and_the_period(spec: RotaSpec) -> None:
    rota = generate_rota(spec)
    days = {day for week in weeks_of(spec) for day in week}
    for shift in rota.shifts:
        start, end = shift.start.astimezone(LONDON), shift.end.astimezone(LONDON)
        assert start.date() == end.date()
        assert start.date() in days
        assert time(6) <= start.time() < end.time() <= time(22)
    worked = [(shift.employee_id, local_date(shift.start)) for shift in rota.shifts]
    assert len(worked) == len(set(worked))


@given(spec=specs())
def test_gap_between_two_shifts_is_at_least_the_daily_rest(spec: RotaSpec) -> None:
    for employee_id, own in shifts_by_employee(generate_rota(spec)).items():
        required = 12 * HOUR if employee_id in young_ids(spec) else 11 * HOUR
        for earlier, later in pairwise(own):
            assert later.start - earlier.end >= required


@given(spec=specs())
def test_every_week_holds_a_long_rest(spec: RotaSpec) -> None:
    by_employee = shifts_by_employee(generate_rota(spec))
    assert len(by_employee) == spec.employees
    for employee_id, own in by_employee.items():
        required = 48 * HOUR if employee_id in young_ids(spec) else 36 * HOUR
        for week in weeks_of(spec):
            # Counted from midnight to midnight, so no rest is borrowed from the weeks
            # on either side or from time outside the rota.
            monday, after = midnight(week[0]), midnight(week[-1] + timedelta(days=1))
            shifts_then = in_week(own, week)
            free_from = [monday, *(shift.end for shift in shifts_then)]
            free_until = [*(shift.start for shift in shifts_then), after]
            pairs = zip(free_from, free_until, strict=True)
            assert max(until - start for start, until in pairs) >= required


@given(spec=specs())
def test_working_time_stays_within_its_limits(spec: RotaSpec) -> None:
    for employee_id, own in shifts_by_employee(generate_rota(spec)).items():
        is_young = employee_id in young_ids(spec)
        longest_day, longest_week = (8, 40) if is_young else (9.5, 48)
        assert all(3 * HOUR <= working_time(s) <= longest_day * HOUR for s in own)
        for week in weeks_of(spec):
            in_total = sum(map(working_time, in_week(own, week)), timedelta())
            assert in_total <= longest_week * HOUR
            assert len(in_week(own, week)) in ((4, 5) if is_young else (4, 5, 6))


@given(spec=specs())
def test_break_is_long_enough_and_not_longer_than_45_minutes(spec: RotaSpec) -> None:
    for shift in generate_rota(spec).shifts:
        if shift.employee_id in young_ids(spec):
            allowed = (30, 45) if working_time(shift) > 4.5 * HOUR else (0, 30)
        else:
            allowed = (20, 45) if working_time(shift) > 6 * HOUR else (0, 45)
        assert allowed[0] <= shift.unpaid_break_minutes <= allowed[1]


def share(matches: list[bool]) -> float:
    return sum(matches) / len(matches)


def test_one_in_ten_is_exactly_at_each_limit() -> None:
    gaps, breaks, days = [], [], []
    young = young_ids(LARGE)
    for seed in range(20):
        rota = generate_rota(LARGE.model_copy(update={"seed": seed}))
        for employee_id, own in shifts_by_employee(rota).items():
            rest = 12 * HOUR if employee_id in young else 11 * HOUR
            gaps += [
                later.start - earlier.end == rest
                for earlier, later in pairwise(own)
                if (local_date(later.start) - local_date(earlier.start)).days == 1
            ]
        adults = [shift for shift in rota.shifts if shift.employee_id not in young]
        long = [shift for shift in adults if working_time(shift) > 6 * HOUR]
        breaks += [shift.unpaid_break_minutes == 20 for shift in long]
        teenagers = [shift for shift in rota.shifts if shift.employee_id in young]
        days += [working_time(shift) == 8 * HOUR for shift in teenagers]
    assert 0.08 < share(gaps) < 0.12
    assert 0.08 < share(breaks) < 0.12
    assert 0.08 < share(days) < 0.12


def test_shifts_start_and_end_at_every_minute_of_the_hour() -> None:
    drawn = generate_rota(LARGE.model_copy(update={"employees": 50})).shifts
    assert {shift.start.minute for shift in drawn} == {*range(60)}
    assert {shift.end.minute for shift in drawn} == {*range(60)}


@given(spec=specs())
def test_ages_do_not_change_during_the_period(spec: RotaSpec) -> None:
    last_day = spec.first_monday + timedelta(weeks=spec.weeks, days=-1)
    for number, employee in enumerate(generate_rota(spec).employees):
        born = employee.date_of_birth
        ages = {
            day.year - born.year - ((day.month, day.day) < (born.month, born.day))
            for day in (spec.first_monday, last_day)
        }
        if number < spec.young_workers:
            assert ages == {16 + number % 2}
        else:
            assert born.year == 1990
            assert min(ages) >= 18


def test_same_spec_gives_the_same_rota() -> None:
    assert generate_rota(LARGE) == generate_rota(LARGE)


def test_another_seed_gives_other_shifts() -> None:
    other = LARGE.model_copy(update={"seed": 8})
    assert generate_rota(LARGE).shifts != generate_rota(other).shifts


def test_days_off_vary_by_employee_and_by_week() -> None:
    by_employee = shifts_by_employee(generate_rota(LARGE))
    patterns = {
        (employee_id, week[0]): frozenset(
            local_date(shift.start).weekday()
            for shift in shifts
            if local_date(shift.start) in week
        )
        for employee_id, shifts in by_employee.items()
        for week in weeks_of(LARGE)
    }
    first_weeks = {days for (_, monday), days in patterns.items() if monday.day == 2}
    first_employee = {days for (who, _), days in patterns.items() if who == "e01"}
    assert len(first_weeks) > 1
    assert len(first_employee) > 1


def test_every_field_of_the_spec_changes_the_id() -> None:
    changes: list[dict[str, object]] = [
        {},
        {"seed": 8},
        {"employees": 11},
        {"weeks": 3},
        {"first_monday": date(2026, 11, 9)},
        {"young_workers": 4},
        {"timezone": "Europe/Dublin"},
    ]
    assert len(changes) == len(RotaSpec.model_fields) + 1
    ids = {generate_rota(LARGE.model_copy(update=change)).id for change in changes}
    assert len(ids) == len(changes)


def test_period_is_the_whole_weeks_of_the_spec() -> None:
    period = generate_rota(LARGE).period
    assert period is not None
    assert (period.start, period.end) == (date(2026, 11, 2), date(2026, 11, 29))


@pytest.mark.parametrize(
    ("day", "hour_in_utc"),
    [
        pytest.param(date(2027, 3, 27), 6, id="before the clocks change"),
        pytest.param(date(2027, 3, 28), 5, id="after the clocks change"),
    ],
)
def test_start_times_follow_the_local_clock(day: date, hour_in_utc: int) -> None:
    changed = {"first_monday": date(2027, 3, 22), "weeks": 1, "employees": 50}
    spec = LARGE.model_copy(update=changed)
    starts = [
        shift.start.astimezone(UTC)
        for shift in generate_rota(spec).shifts
        if local_date(shift.start) == day
    ]
    # With 50 people somebody starts at 06:00 in London, the earliest there is.
    assert min(starts).time() == time(hour_in_utc)


def test_json_carries_the_offset_of_each_side_of_a_clock_change() -> None:
    spec = LARGE.model_copy(update={"first_monday": date(2027, 3, 22), "weeks": 1})
    rota = generate_rota(spec)
    written = render_rota(rota)
    offsets = {
        (moment[:10] >= "2027-03-28", moment[-6:])
        for shift in json.loads(written)["shifts"]
        for moment in (shift["start"], shift["end"])
    }
    assert offsets == {(False, "+00:00"), (True, "+01:00")}
    assert Rota.model_validate_json(written) == rota


def run_generate(options: str, *more: str) -> Result:
    return CliRunner().invoke(app, ["generate", *options.split(), *more])


# CI runs this on every supported Python version, so it fails if one of them draws other
# numbers from the same seed.
def test_command_prints_the_golden_rota() -> None:
    result = run_generate(GOLDEN_OPTIONS)
    assert result.exit_code == 0
    assert result.stdout_bytes == GOLDEN.read_bytes()


def test_rota_written_to_a_file_has_the_same_bytes_and_no_findings(
    tmp_path: Path,
) -> None:
    rota_file = tmp_path / "rota.json"
    written = run_generate(GOLDEN_OPTIONS, "--out", str(rota_file))
    assert (written.exit_code, written.stdout) == (0, "")
    assert rota_file.read_bytes() == GOLDEN.read_bytes()
    checked = CliRunner().invoke(app, ["check", str(rota_file)])
    assert (checked.exit_code, checked.stdout) == (0, "no findings\n")


def test_readme_shows_the_real_output_for_a_generated_rota(tmp_path: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    rota_file = tmp_path / "rota.json"
    run_generate(GOLDEN_OPTIONS, "--out", str(rota_file))
    checked = CliRunner().invoke(app, ["check", str(rota_file)])
    assert (
        f"shiftproof generate {GOLDEN_OPTIONS} --out rota.json\n"
        "uv run shiftproof check rota.json\n```\n\n"
        f"The check prints:\n\n```text\n{checked.stdout}```\n"
    ) in readme


@pytest.mark.parametrize(
    ("options", "message"),
    [
        pytest.param(
            "--employees 4 --start 2026-11-03",
            "first_monday: must be a Monday, and 2026-11-03 is not",
            id="starts on a Tuesday",
        ),
        pytest.param(
            "--employees 4 --young 5",
            "5 young workers do not fit among 4 employees",
            id="more young workers than employees",
        ),
        pytest.param(
            "--employees 4 --start 9999-12-27",
            "date value out of range",
            id="ends after the last date there is",
        ),
    ],
)
def test_impossible_options_are_refused(options: str, message: str) -> None:
    result = run_generate(f"--seed 7 --weeks 1 {options}")
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"{message}\n"


def test_unwritable_file_is_refused(tmp_path: Path) -> None:
    missing = tmp_path / "missing" / "rota.json"
    result = run_generate(GOLDEN_OPTIONS, "--out", str(missing))
    assert result.exit_code == 2
    assert result.stderr == f"cannot write {missing}: No such file or directory\n"
