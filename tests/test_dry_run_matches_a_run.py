"""What a dry run measures is what a run sends, so both are made and compared."""

from pathlib import Path

import pytest

pytest.importorskip("inspect_ai")

from inspect_ai.log import read_eval_log

from shiftproof.dry_run.forecast import Forecast, Guesses, PlannedRun, forecast
from shiftproof.scoring.usage import Prices
from tests.built_sets import BuiltSets, command

pytestmark = pytest.mark.usefixtures("counted_without_the_network")


@pytest.fixture
def measured(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The texts that the dry runs of a test have measured."""
    texts: list[str] = []

    def remember(run: PlannedRun, guesses: Guesses, prices: Prices | None) -> Forecast:
        texts.extend(run.prompts)
        return forecast(run, guesses, prices)

    monkeypatch.setattr("shiftproof.dry_run_command.forecast", remember)
    return texts


@pytest.mark.parametrize("rules", ["given", "unspecified"])
def test_a_dry_run_measures_the_very_text_that_a_run_sends(
    sets: BuiltSets, measured: list[str], rules: str, tmp_path: Path
) -> None:
    run = (*sets.suite.group, "run", sets.first, "--model", "mockllm/model")
    options = ("--rules", rules, "--limit", 3)
    assert command(*run, *options, "--dry-run").exit_code == 0

    out = tmp_path / "out"
    assert command(*run, *options, "--out", out).exit_code == 0
    (log,) = (out / "logs").iterdir()
    samples = read_eval_log(log).samples or []
    assert [sample.input for sample in samples] == measured
    assert [sample.messages[0].text for sample in samples] == measured
    assert len(set(measured)) == 3
