from datetime import date
from pathlib import Path

from shiftproof.config.loader import load_from_path


def test_loads_a_fictional_jurisdiction_from_a_path(zz_path: Path) -> None:
    resolved = load_from_path(zz_path, date(2026, 1, 1))
    assert resolved.jurisdiction == "ZZ"
    assert resolved.daily_rest.parameters.adult_min_hours == 7
    assert [tier.break_minutes for tier in resolved.breaks.parameters.adult] == [7, 14]
