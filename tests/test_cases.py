from datetime import date, timedelta

import pytest

from shiftproof.cases.generate import generate_rota
from shiftproof.cases.limits import (
    ADULT,
    ADULT_AGE,
    YOUNG,
    YOUNG_AGE,
    Limits,
    limits_for,
)
from shiftproof.cases.spec import RotaSpec
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.schema import BreakTier, RestOption
from shiftproof.model import Jurisdiction
from tests.builders import AGED_16, AGED_17, CHILD, TURNS_18_ON_3_NOV, worker

SPEC = RotaSpec(
    seed=1, employees=6, weeks=2, first_monday=date(2026, 11, 2), young_workers=2
)
MINUTE = timedelta(minutes=1)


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
    assert YOUNG.longest_day == timedelta(hours=hours.max_hours_per_day)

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
