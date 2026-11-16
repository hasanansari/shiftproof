import subprocess
import sys
from datetime import date
from pkgutil import iter_modules

import pytest
import yaml
from typer.testing import CliRunner

from shiftproof import __version__, rules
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


def test_info_counts_every_rule_module() -> None:
    modules = {module.name for module in iter_modules(rules.__path__)}
    rule_modules = modules - {"registry", "support"}
    # A fresh process, because a rule that any test imports is registered in this one.
    code = "from shiftproof.cli import app; app(['info'])"
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert f"registered rules: {len(rule_modules)}\n" in result.stdout


def test_config_prints_the_resolved_parameters() -> None:
    result = runner.invoke(app, ["config", "GB", "--as-of", "2026-11-02"])
    resolved = load_jurisdiction(Jurisdiction.GB, date(2026, 11, 2))
    assert result.exit_code == 0
    assert result.stdout == render_config(resolved)


def test_config_requires_a_date() -> None:
    assert runner.invoke(app, ["config", "GB"]).exit_code != 0


@pytest.mark.parametrize(
    ("jurisdiction", "as_of", "message"),
    [
        ("NI", "2026-11-02", "no configuration for jurisdiction NI"),
        ("GB", "1990-01-01", "no young_worker_under_age entry applies on 1990-01-01"),
        # The Act on young people started on 2 January 1997 and the one on working
        # time on 1 March 1998.
        ("IE", "1997-01-01", "no young_worker_under_age entry applies on 1997-01-01"),
        ("IE", "1997-01-02", "no daily_rest entry applies on 1997-01-02"),
        ("IE", "1998-02-28", "no daily_rest entry applies on 1998-02-28"),
    ],
)
def test_config_without_parameters_is_one_line(
    jurisdiction: str, as_of: str, message: str
) -> None:
    result = runner.invoke(app, ["config", jurisdiction, "--as-of", as_of])
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == f"{message}\n"


@pytest.mark.parametrize(
    ("as_of", "minimum_working_age"),
    [
        ("1998-03-01", ("1997-01-02", "UNVERIFIED")),
        ("2002-07-04", ("1997-01-02", "UNVERIFIED")),
        ("2002-07-05", ("2002-07-05", "IN_FORCE")),
        ("2026-11-16", ("2002-07-05", "IN_FORCE")),
    ],
)
def test_irish_entries_follow_the_commencement_dates(
    as_of: str, minimum_working_age: tuple[str, str]
) -> None:
    result = runner.invoke(app, ["config", "IE", "--as-of", as_of])
    assert result.exit_code == 0
    _, _, *groups = yaml.safe_load(result.stdout).items()
    assert {
        name: (entry["effective_from"], entry["status"]) for name, entry in groups
    } == {
        "young_worker_under_age": ("1997-01-02", "IN_FORCE"),
        "minimum_working_age": minimum_working_age,
        "daily_rest": ("1998-03-01", "IN_FORCE"),
        "breaks": ("1998-03-01", "IN_FORCE"),
        "weekly_rest": ("1998-03-01", "IN_FORCE"),
        "young_worker_hours": ("1997-01-02", "IN_FORCE"),
    }
