from datetime import date
from pathlib import Path

import pytest

from shiftproof.config.loader import load_from_path, load_jurisdiction
from shiftproof.config.resolve import NotConfiguredError
from shiftproof.model import Jurisdiction

GB = {
    "young_worker_under_age": {"age": 18},
    "minimum_working_age": {"age": 16},
    "daily_rest": {"adult_min_hours": 11, "young_min_hours": 12},
    "breaks": {
        "adult": [{"working_time_over_minutes": 360, "break_minutes": 20}],
        "young": [{"working_time_over_minutes": 270, "break_minutes": 30}],
        "adult_parts_may_count": False,
        "young_parts_may_count": True,
        "each_stretch_may_count": False,
    },
    "weekly_rest": {
        "adult": [
            {"rest_periods": 1, "rest_hours": 24, "period_days": 7, "in_doubt": False},
            {"rest_periods": 2, "rest_hours": 24, "period_days": 14, "in_doubt": False},
            {"rest_periods": 1, "rest_hours": 48, "period_days": 14, "in_doubt": False},
        ],
        "young": [
            {"rest_periods": 1, "rest_hours": 48, "period_days": 7, "in_doubt": False}
        ],
        "week_start": "MONDAY",
    },
    "young_worker_hours": {
        "max_hours_per_day": 8,
        "max_hours_per_week": 40,
        "week_start": "MONDAY",
    },
}

# Typed from the Acts: sections 11 to 13 of the Organisation of Working Time Act 1997,
# and sections 1(1) and 6(1) of the Protection of Young Persons (Employment) Act 1996.
IRELAND = {
    "young_worker_under_age": {"age": 18},
    "minimum_working_age": {"age": 16},
    "daily_rest": {"adult_min_hours": 11, "young_min_hours": 12},
    "breaks": {
        "adult": [
            {"working_time_over_minutes": 4 * 60 + 30, "break_minutes": 15},
            {"working_time_over_minutes": 6 * 60, "break_minutes": 30},
        ],
        "young": [{"working_time_over_minutes": 4 * 60 + 30, "break_minutes": 30}],
        "adult_parts_may_count": True,
        "young_parts_may_count": False,
        "each_stretch_may_count": True,
    },
    "weekly_rest": {
        "adult": [
            {"rest_periods": 1, "rest_hours": 24, "period_days": 7, "in_doubt": False},
            {"rest_periods": 2, "rest_hours": 24, "period_days": 14, "in_doubt": False},
            {"rest_periods": 1, "rest_hours": 48, "period_days": 14, "in_doubt": False},
        ],
        "young": [
            {"rest_periods": 1, "rest_hours": 48, "period_days": 7, "in_doubt": False},
            {"rest_periods": 2, "rest_hours": 24, "period_days": 7, "in_doubt": True},
        ],
        "week_start": "ANY_DAY",
    },
    "young_worker_hours": {
        "max_hours_per_day": 8,
        "max_hours_per_week": 40,
        "week_start": "ANY_DAY",
    },
}


def test_loads_a_fictional_jurisdiction_from_a_path(zz_path: Path) -> None:
    resolved = load_from_path(zz_path, date(2026, 1, 1))
    assert resolved.jurisdiction == "ZZ"
    assert resolved.daily_rest.parameters.adult_min_hours == 7
    assert [tier.break_minutes for tier in resolved.breaks.parameters.adult] == [7, 14]


@pytest.mark.parametrize(
    ("jurisdiction", "parameters"),
    [(Jurisdiction.GB, GB), (Jurisdiction.IE, IRELAND)],
)
def test_packaged_file_loads_with_its_parameters(
    jurisdiction: Jurisdiction, parameters: dict[str, object]
) -> None:
    resolved = load_jurisdiction(jurisdiction, date(2026, 11, 2))
    groups = resolved.model_dump(mode="json", exclude={"jurisdiction", "as_of"})
    assert {name: entry["parameters"] for name, entry in groups.items()} == parameters


def test_jurisdiction_without_a_file_is_named_in_the_error() -> None:
    with pytest.raises(NotConfiguredError, match="for jurisdiction NI"):
        load_jurisdiction(Jurisdiction.NI, date(2026, 11, 2))
