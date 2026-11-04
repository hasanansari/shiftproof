from datetime import date, timedelta
from typing import Any

import pytest
from pydantic import ValidationError

from shiftproof.config.resolve import NotConfiguredError, resolve
from shiftproof.config.schema import JurisdictionConfig, ParameterStatus

CHANGE = date(2010, 1, 1)


@pytest.mark.parametrize(
    ("days_after_change", "adult_hours"),
    [(-1, 5), (0, 7), (1, 7)],
    ids=["day before", "day of", "day after"],
)
def test_entry_applies_from_its_effective_date(
    zz_config: JurisdictionConfig, days_after_change: int, adult_hours: int
) -> None:
    resolved = resolve(zz_config, CHANGE + timedelta(days=days_after_change))
    assert resolved.daily_rest.parameters.adult_min_hours == adult_hours


def test_planned_entry_is_never_selected(zz_config: JurisdictionConfig) -> None:
    resolved = resolve(zz_config, date(2030, 1, 1))
    assert resolved.daily_rest.effective_from == CHANGE


def test_unverified_status_is_carried(zz_config: JurisdictionConfig) -> None:
    resolved = resolve(zz_config, CHANGE)
    assert resolved.daily_rest.status is ParameterStatus.UNVERIFIED
    assert resolved.breaks.status is ParameterStatus.IN_FORCE


def test_date_before_every_entry_raises(zz_config: JurisdictionConfig) -> None:
    message = "no young_worker_under_age entry applies on 1999-12-31"
    with pytest.raises(NotConfiguredError, match=message):
        resolve(zz_config, date(1999, 12, 31))


def test_group_with_only_planned_entries_raises(zz_document: dict[str, Any]) -> None:
    zz_document["young_worker_hours"][0]["status"] = "PLANNED"
    config = JurisdictionConfig.model_validate(zz_document)
    with pytest.raises(ValueError, match="no young_worker_hours entry applies"):
        resolve(config, CHANGE)


def test_resolved_config_is_immutable(zz_config: JurisdictionConfig) -> None:
    resolved = resolve(zz_config, CHANGE)
    with pytest.raises(ValidationError, match="frozen"):
        resolved.jurisdiction = "GB"  # type: ignore[misc]  # the write is under test
