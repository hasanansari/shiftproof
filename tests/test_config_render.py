from datetime import date

import yaml

from shiftproof.config.render import render_config
from shiftproof.config.resolve import resolve
from shiftproof.config.schema import JurisdictionConfig


def test_render_shows_values_status_and_source(zz_config: JurisdictionConfig) -> None:
    text = render_config(resolve(zz_config, date(2026, 1, 1)))
    assert text.startswith("jurisdiction: ZZ\nas_of: '2026-01-01'\n")
    daily_rest = yaml.safe_load(text)["daily_rest"]
    assert daily_rest["status"] == "UNVERIFIED"
    assert daily_rest["source"]["url"] == "https://example.invalid/amendment"
    assert daily_rest["parameters"] == {"adult_min_hours": 7, "young_min_hours": 8}
