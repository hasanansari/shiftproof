from pathlib import Path

import pytest
from typer.testing import CliRunner

from shiftproof.checker import CheckResult
from shiftproof.cli import app

ROOT = Path(__file__).parents[1]
ROTAS = ROOT / "examples" / "rotas"
GOLDEN = ROOT / "tests" / "golden"

EXPECTED = {
    "clean": (0, []),
    "close_then_open": (1, ["VIOLATION daily_rest"]),
    "fortnight_off": (0, []),
    "ireland_clean": (0, []),
    "ireland_close_then_open": (1, ["VIOLATION daily_rest"]),
    "ireland_no_break": (1, ["VIOLATION breaks"]),
    "ireland_seven_days_straight": (0, ["NEEDS_REVIEW weekly_rest"]),
    "ireland_seventeen_long_day": (1, ["VIOLATION young_hours"]),
    "ireland_two_weeks_straight": (1, ["VIOLATION weekly_rest"]),
    "no_break": (1, ["VIOLATION breaks"]),
    "seven_days_straight": (1, ["VIOLATION weekly_rest"]),
    "seventeen_long_day": (1, ["VIOLATION young_hours"]),
    "side_by_side": (1, ["VIOLATION breaks", "VIOLATION breaks"]),
    "sixteen_year_old": (0, ["NEEDS_REVIEW daily_rest"]),
}


def golden(name: str) -> str:
    return (GOLDEN / name).read_text(encoding="utf-8")


def test_every_example_has_an_expectation() -> None:
    assert {path.stem for path in ROTAS.iterdir()} == set(EXPECTED)


@pytest.mark.parametrize("example", EXPECTED)
@pytest.mark.parametrize(
    ("output_format", "suffix"), [("text", "txt"), ("json", "json")]
)
def test_example_prints_its_golden_output(
    example: str, output_format: str, suffix: str
) -> None:
    rota_file = ROTAS / f"{example}.json"
    arguments = ["check", str(rota_file), "--format", output_format]
    result = CliRunner().invoke(app, arguments)
    exit_code, _ = EXPECTED[example]
    assert result.exit_code == exit_code
    assert result.stdout == golden(f"{example}.{suffix}")


@pytest.mark.parametrize("example", EXPECTED)
def test_golden_findings_are_the_ones_the_name_promises(example: str) -> None:
    result = CheckResult.model_validate_json(golden(f"{example}.json"))
    _, findings = EXPECTED[example]
    assert [
        f"{finding.severity} {finding.rule_id}" for finding in result.findings
    ] == findings


def test_fortnight_off_is_a_violation_without_its_flag(tmp_path: Path) -> None:
    rota = (ROTAS / "fortnight_off.json").read_text(encoding="utf-8")
    weekly = tmp_path / "rota.json"
    weekly.write_text(
        rota.replace('"fortnightly_rest": true', '"fortnightly_rest": false'),
        encoding="utf-8",
    )
    result = CliRunner().invoke(app, ["check", str(weekly)])
    assert result.exit_code == 1
    assert "16h00m, 24h required" in result.stdout


@pytest.mark.parametrize("example", ["close_then_open", "side_by_side"])
def test_readme_shows_the_real_output(example: str) -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert golden(f"{example}.txt") in readme
