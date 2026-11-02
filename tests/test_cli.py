from datetime import date

from typer.testing import CliRunner

from shiftproof import __version__
from shiftproof.cli import app
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.render import render_config
from shiftproof.model import Jurisdiction
from shiftproof.rules.registry import registered_rules

runner = CliRunner()


def test_version_flag_prints_the_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.stdout == f"shiftproof {__version__}\n"


def test_info_prints_the_version_and_rule_count() -> None:
    result = runner.invoke(app, ["info"])
    assert result.exit_code == 0
    assert result.stdout == (
        f"version: {__version__}\nregistered rules: {len(registered_rules())}\n"
    )


def test_config_prints_the_resolved_parameters() -> None:
    result = runner.invoke(app, ["config", "GB", "--as-of", "2026-11-02"])
    resolved = load_jurisdiction(Jurisdiction.GB, date(2026, 11, 2))
    assert result.exit_code == 0
    assert result.stdout == render_config(resolved)


def test_config_requires_a_date() -> None:
    assert runner.invoke(app, ["config", "GB"]).exit_code != 0
