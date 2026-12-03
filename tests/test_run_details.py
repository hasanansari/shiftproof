"""What an answers file can say about its runs, and what the report makes of it."""

import json
from pathlib import Path
from typing import NamedTuple

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner, Result

from shiftproof.cli import app
from shiftproof.scoring.answers import Tokens, read_predictions
from shiftproof.scoring.key import read_key
from shiftproof.scoring.summary import ScoreReport, score_runs
from shiftproof.scoring.usage import Prices

PLACE = {"rule_id": "breaks", "employee_id": "e03", "business_date": "2026-11-05"}
KEY = [
    {
        "id": f"case-00{number}",
        "family": "breaks",
        "margin": "clear",
        "answer": [PLACE | {"severity": "VIOLATION"}],
    }
    for number in (1, 2, 3)
]
RIGHT = {"claims": [PLACE]}
META = {
    "model": "maker/name",
    "prompt_version": "v1",
    "rules": "given",
    "epochs": 2,
    "cases": 3,
}
RUNS = [
    {
        "tokens": {"input": 9000, "output": 600},
        "cases": {"case-001": RIGHT, "case-002": RIGHT, "case-003": {"claims": []}},
    },
    {"tokens": {"input": 9000, "output": 1400}, "cases": {"case-001": RIGHT}},
]


class Files(NamedTuple):
    key: Path
    answers: Path


@pytest.fixture
def files(tmp_path: Path) -> Files:
    files = Files(tmp_path / "key.json", tmp_path / "answers.json")
    files.key.write_text(json.dumps(KEY))
    files.answers.write_text(json.dumps({"meta": META, "runs": RUNS}))
    return files


def score(files: Files, *options: object) -> Result:
    arguments = ["score", *map(str, files), *map(str, options)]
    return CliRunner().invoke(app, arguments)


def test_report_starts_with_where_the_answers_come_from(files: Files) -> None:
    lines = score(files).stdout.splitlines()
    assert lines[:3] == [
        "model: maker/name",
        "prompt v1, rules given, 2 epochs of 3 cases",
        "3 cases, 2 runs",
    ]


def test_report_shows_tokens_for_each_run_and_passing_case(files: Files) -> None:
    text = score(files).stdout
    assert (
        "\ntokens in run 1: 9,000 in, 600 out"
        "\ntokens in run 2: 9,000 in, 1,400 out"
        "\ntokens per passing case: 6,000 in, 667 out\n"
    ) in text
    assert "cost" not in text


def test_cost_is_the_whole_bill_shared_among_the_passing_cases(files: Files) -> None:
    text = score(files, "--price-in", 2, "--price-out", "7.5").stdout
    # (18,000 x 2 + 2,000 x 7.5) / 1,000,000 = 0.051 for three passing cases.
    assert (
        "\ncost per passing case: 0.017000, "
        "at your prices of 2 in and 7.5 out per million tokens\n"
    ) in text


def test_a_price_is_for_exactly_a_million_tokens() -> None:
    tokens = Tokens(input=1_000_000, output=2_000_000)
    assert Prices(input=3, output=0.5).cost_of(tokens) == 4


def test_json_has_the_same_details(files: Files) -> None:
    result = score(files, "--price-in", 2, "--price-out", 7.5, "--format", "json")
    report = ScoreReport.model_validate_json(result.stdout)
    assert report.meta is not None
    assert report.meta.model_dump(mode="json") == META | {
        "settings": {},
        "max_connections": None,
        "set": None,
    }
    assert report.usage is not None
    assert report.usage.passing_case is not None
    assert report.usage.passing_case.cost is not None
    assert report.usage.passing_case.cost.amount == pytest.approx(0.017)


def test_nothing_is_divided_by_zero_passing_cases(files: Files) -> None:
    run = RUNS[0] | {"cases": {}}
    files.answers.write_text(json.dumps({"runs": [run]}))
    text = score(files, "--price-in", 2, "--price-out", 7.5).stdout
    assert "\ntokens per passing case: n/a, no case passed\n" in text
    assert "cost" not in text


def test_tokens_are_left_out_unless_every_run_has_them(files: Files) -> None:
    files.answers.write_text(json.dumps({"runs": [RUNS[0], {"cases": {}}]}))
    assert "tokens" not in score(files).stdout


@pytest.mark.parametrize(
    ("options", "message"),
    [
        pytest.param(
            ["--price-in", 2], "--price-in and --price-out go together", id="only in"
        ),
        pytest.param(
            ["--price-out", 0], "--price-in and --price-out go together", id="only out"
        ),
    ],
)
def test_one_price_alone_is_refused(
    options: list[object], message: str, files: Files
) -> None:
    result = score(files, *options)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"{message}\n"


def test_prices_without_token_counts_are_refused(files: Files) -> None:
    files.answers.write_text(json.dumps({"runs": [{"cases": {}}]}))
    result = score(files, "--price-in", 2, "--price-out", 7.5)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"{files.answers} has no token counts to price\n"


def limited_to(cases: int, answered: dict[str, object]) -> bytes:
    meta = META | {"epochs": 1, "cases": cases}
    return json.dumps({"meta": meta, "runs": [{"cases": answered}]}).encode()


def test_a_limited_run_is_scored_on_the_first_cases_in_id_order() -> None:
    key = read_key(json.dumps(KEY[::-1]).encode())
    report = score_runs(key, read_predictions(limited_to(2, {"case-001": RIGHT})))
    assert (report.all_runs.cases, report.cases_not_asked) == (2, 1)
    # Of the two cases that were asked, the one without an answer still fails.
    assert [each.key.id for each in report.failed_cases] == ["case-002"]


def test_the_report_says_that_a_run_was_limited(files: Files) -> None:
    files.answers.write_bytes(limited_to(1, {"case-001": RIGHT}))
    lines = score(files).stdout.splitlines()
    assert lines[1:4] == [
        "prompt v1, rules given, 1 epoch of 1 case",
        "not asked and not scored: 2 cases of the key",
        "1 case, 1 run, with 95% intervals",
    ]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"epochs": 3}, id="more epochs than runs"),
        pytest.param({"cases": 2}, id="fewer cases than answers"),
    ],
)
def test_meta_that_does_not_fit_the_runs_is_rejected(change: dict[str, int]) -> None:
    document = json.dumps({"meta": META | change, "runs": RUNS}).encode()
    with pytest.raises(ValidationError, match="another number of epochs or cases"):
        read_predictions(document)
