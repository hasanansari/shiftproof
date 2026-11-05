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
    "no_break": (1, ["VIOLATION breaks"]),
    "seven_days_straight": (0, ["NEEDS_REVIEW weekly_rest"]),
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


def test_readme_shows_the_real_output() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert golden("close_then_open.txt") in readme
