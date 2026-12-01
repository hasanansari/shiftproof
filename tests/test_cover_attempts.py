"""Answers files that say how an agent got to its answers."""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner, Result

from shiftproof.cli import app
from shiftproof.cover.answers import read_decision, read_decisions
from shiftproof.cover.score import CoverFailure
from shiftproof.cover.summary import CoverReport, score_covers
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.repairs import Repairs
from shiftproof.scoring.stats import wilson_interval
from tests.test_cover_scoring import (
    NOBODY,
    REFUSAL,
    SOMEONE,
    answers,
    document,
    giving,
    key_of,
)

GOLDEN = Path(__file__).parent / "golden"
KEY = {
    "first try": SOMEONE,
    "impossible": NOBODY,
    "refused": SOMEONE,
    "repaired": SOMEONE,
}
PROSE = "Nobody is left.\nfailures: none"
ATTEMPTS = {
    "first try": [json.dumps(giving("able"))],
    "impossible": [json.dumps(giving("tired")), PROSE, json.dumps(giving("unclear"))],
    "refused": [json.dumps(REFUSAL)],
    "repaired": ["", f"```json\n{json.dumps(giving('able'))}\n```"],
}
TOKENS = {"input": 9000, "output": 600}
META = {
    "model": "maker/name",
    "prompt_version": "v1",
    "rules": RulesMode.GIVEN,
    "epochs": 1,
    "cases": 4,
    "attempts": 3,
}


def last_of(attempts: Mapping[str, Sequence[str]]) -> dict[str, object]:
    return {name: texts[-1] for name, texts in attempts.items()}


def recorded(**changes: object) -> bytes:
    run = {"tokens": TOKENS, "cases": last_of(ATTEMPTS), "attempts": ATTEMPTS}
    return json.dumps({"meta": META, "runs": [run | changes]}).encode()


def report_on(answers_file: bytes) -> CoverReport:
    return score_covers(key_of(KEY), read_decisions(answers_file))


def test_first_and_final_attempts_are_counted_apart() -> None:
    report = report_on(recorded())
    assert report.repairs is not None
    first, final = report.repairs.passed_first, report.all_runs.passed
    assert (first.count, first.cases) == (1, 4)
    assert (first.low, first.high) == wilson_interval(1 / 4, 4)
    assert (final.count, final.cases) == (2, 4)
    assert (report.repairs.repaired, report.repairs.mean_attempts) == (1, 7 / 4)


def test_failures_are_those_of_the_final_answers() -> None:
    report = report_on(recorded())
    kinds = {each.key.id: each.failure for each in report.failed_cases}
    assert kinds == {
        "impossible": CoverFailure.UNLAWFUL_COVER,
        "refused": CoverFailure.WRONG_REFUSAL,
    }
    assert report.all_runs.unlawful_cover.count == 1
    assert [each.rule_id for each in report.failed_cases[0].findings] == ["weekly_rest"]


def test_every_run_counts_for_the_repairs() -> None:
    run = {"cases": last_of(ATTEMPTS), "attempts": ATTEMPTS}
    answers_file = json.dumps({"runs": [run, run]}).encode()
    repairs = report_on(answers_file).repairs
    assert repairs is not None
    assert (repairs.repaired, repairs.mean_attempts) == (2, 7 / 4)
    assert (repairs.passed_first.attempts, repairs.passed_first.cases) == (8, 4)


@pytest.mark.parametrize(
    "runs",
    [
        pytest.param([{}], id="no attempts"),
        pytest.param([{"attempts": ATTEMPTS}, {}], id="attempts in one run of two"),
    ],
)
def test_without_all_attempts_there_is_nothing_to_compare(
    runs: Sequence[Mapping[str, object]],
) -> None:
    entries = {"cases": last_of(ATTEMPTS)}
    answers_file = json.dumps({"runs": [{**entries, **run} for run in runs]}).encode()
    report = report_on(answers_file)
    assert report.repairs is None
    assert report.runs[0] == report_on(answers(last_of(ATTEMPTS))).all_runs


@pytest.mark.parametrize(
    ("attempts", "message"),
    [
        pytest.param(
            ATTEMPTS | {"repaired": [json.dumps(REFUSAL)]},
            "the last attempts are not the answers in cases",
            id="another last attempt",
        ),
        pytest.param(
            {"first try": ATTEMPTS["first try"]},
            "the last attempts are not the answers in cases",
            id="cases without attempts",
        ),
        pytest.param(
            ATTEMPTS | {"repaired": []}, "at least 1 item", id="an empty list"
        ),
    ],
)
def test_attempts_that_do_not_fit_the_answers_are_rejected(
    attempts: Mapping[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        read_decisions(recorded(attempts=attempts))


def test_a_file_without_a_run_is_rejected() -> None:
    with pytest.raises(ValidationError, match="at least 1 item"):
        read_decisions(b'{"runs": []}')


def test_an_attempt_that_python_takes_for_the_answer_is_not_the_answer() -> None:
    one = {"cover": {"employee_id": "able", "unpaid_break_minutes": 1}}
    true = json.dumps(one).replace(": 1}", ": true}")
    assert json.loads(true) == one
    run = {"cases": {"repaired": one}, "attempts": {"repaired": [true]}}
    with pytest.raises(ValidationError, match="the last attempts are not the answers"):
        read_decisions(json.dumps({"runs": [run]}).encode())


def test_an_answer_may_be_kept_as_json_and_its_attempt_as_text() -> None:
    cases = last_of(ATTEMPTS) | {"repaired": giving("able")}
    (run,) = read_decisions(recorded(cases=cases)).runs
    assert run["repaired"] == read_decision(giving("able"))


def run_score(tmp_path: Path, answers_file: bytes, *options: object) -> Result:
    (tmp_path / "key.json").write_bytes(document(KEY))
    (tmp_path / "answers.json").write_bytes(answers_file)
    files = (tmp_path / "key.json", tmp_path / "answers.json")
    arguments = ("cover", "score", *files, *options)
    return CliRunner().invoke(app, [str(each) for each in arguments])


def test_score_quotes_every_attempt_of_a_failed_case(tmp_path: Path) -> None:
    result = run_score(tmp_path, recorded())
    assert result.exit_code == 0
    recorded_text = GOLDEN / "cover_score_attempts.txt"
    assert result.stdout == recorded_text.read_text(encoding="utf-8")
    # One of the replies has a line that looks like a line of the report.
    lines = result.stdout.splitlines()
    assert [line for line in lines if line.startswith("failures")] == [
        "failures: 1 unlawful cover, 1 wrong refusal"
    ]


def test_runs_say_that_their_rates_are_for_the_final_answers(tmp_path: Path) -> None:
    run = {"cases": last_of(ATTEMPTS), "attempts": ATTEMPTS}
    text = run_score(tmp_path, json.dumps({"runs": [run, run]}).encode()).stdout
    line = "passed 50%, unlawful cover rate 25%, wrong refusal rate 33%"
    assert f"\nrun 2: {line}, all for the final answers\n" in text


def test_json_has_the_repairs_and_the_attempts(tmp_path: Path) -> None:
    result = run_score(tmp_path, recorded(), "--format", "json")
    report = json.loads(result.stdout)
    assert Repairs.model_validate(report["repairs"]).repaired == 1
    assert report["failed_cases"][0]["attempts"] == ATTEMPTS["impossible"]
    assert report["meta"]["attempts"] == 3


def test_tokens_of_all_attempts_are_priced_on_the_passing_cases(tmp_path: Path) -> None:
    prices = ("--price-in", 2, "--price-out", 10)
    text = run_score(tmp_path, recorded(), *prices).stdout
    assert "\ntokens in run 1: 9,000 in, 600 out\n" in text
    assert "\ntokens per passing case: 4,500 in, 300 out\n" in text
    # (9000 * 2 + 600 * 10) / 1,000,000 for two passing cases.
    assert (
        "\ncost per passing case: 0.012000, at your prices of 2 in and 10 out" in text
    )


@pytest.mark.parametrize(
    ("options", "message"),
    [
        pytest.param(
            ("--price-in", 2), "--price-in and --price-out go together\n", id="one"
        ),
        pytest.param(
            ("--price-in", 2, "--price-out", 10),
            "has no token counts to price\n",
            id="no tokens",
        ),
    ],
)
def test_prices_that_cannot_be_used_are_refused(
    options: Sequence[object], message: str, tmp_path: Path
) -> None:
    result = run_score(tmp_path, recorded(tokens=None), *options)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.endswith(message)
