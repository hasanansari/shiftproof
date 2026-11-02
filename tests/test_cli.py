from typer.testing import CliRunner

from shiftproof import __version__
from shiftproof.cli import app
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
