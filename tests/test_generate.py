from datetime import date

import pytest
from pydantic import ValidationError

from shiftproof.cases.spec import RotaSpec

SMALLEST = RotaSpec(seed=0, employees=1, weeks=1, first_monday=date(2026, 11, 2))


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
