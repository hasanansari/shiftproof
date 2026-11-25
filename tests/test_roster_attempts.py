"""Rosters that an agent repaired, or failed to."""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from shiftproof.cli import app
from shiftproof.roster.answers import read_rosters
from shiftproof.roster.judge import RosterFailure
from shiftproof.roster.key import Band, RosterCase
from shiftproof.roster.summary import RosterReport, score_rosters
from shiftproof.scoring.repairs import Repairs
from shiftproof.scoring.stats import wilson_interval
from shiftproof.set_files import write_roster_files
from tests.builders import open_week, worker
from tests.test_roster_scoring import LAWFUL, Entry, assigned, case_of, renamed

GOLDEN = Path(__file__).parent / "golden"


def alone_all_week() -> RosterCase:
    """Five slots for one employee, which is a normal week and not a loose one."""
    days = [(f"2026-11-0{day}T09:00", f"2026-11-0{day}T16:00") for day in range(2, 7)]
    brief = open_week(*days, employees=[worker(employee_id="e01")])
    return case_of(brief.model_copy(update={"id": "worse"}))


CASES = [
    renamed("at-once"),
    renamed("given-up"),
    renamed("repaired"),
    alone_all_week(),
]
FIRST, SECOND, THIRD, FOURTH = LAWFUL
PROSE = "I cannot do this.\nfailures: none"


def reply(*entries: Entry) -> str:
    return json.dumps(assigned(*entries))


def same_break(minutes: int, slots: int) -> str:
    numbers = range(1, slots + 1)
    return reply(*((f"s{number:02}", "e01", minutes) for number in numbers))


ATTEMPTS = {
    "at-once": [reply(*LAWFUL)],
    "given-up": [reply(FIRST, SECOND, THIRD), PROSE, reply(FIRST, ("s02", "e01", 0))],
    "repaired": [
        reply(FIRST, ("s02", "e02", 0), THIRD, FOURTH),
        f"```json\n{reply(*LAWFUL)}\n```",
    ],
    "worse": [same_break(10, slots=5), same_break(20, slots=4)],
}
META = {
    "model": "maker/name",
    "prompt_version": "v1",
    "rules": "given",
    "epochs": 1,
    "cases": 4,
    "attempts": 3,
}
RUN = {
    "tokens": {"input": 9000, "output": 600},
    "cases": {name: texts[-1] for name, texts in ATTEMPTS.items()},
    "attempts": ATTEMPTS,
}


def recorded(*runs: Mapping[str, object], **frame: object) -> bytes:
    return json.dumps({"meta": META, "runs": runs or [RUN]} | frame).encode()


def report_on(answers_file: bytes) -> RosterReport:
    return score_rosters(CASES, read_rosters(answers_file))


def test_every_number_is_there_for_the_first_and_the_final_attempt() -> None:
    report = report_on(recorded())
    first, final = report.first_attempt, report.all_runs.total
    assert first is not None
    assert [(each.passed.count, each.lawful.count) for each in (first, final)] == [
        (1, 2),
        (2, 3),
    ]
    assert (first.passed.low, first.passed.high) == wilson_interval(1 / 4, 4)
    assert first.coverage == pytest.approx((1 + 3 / 4 + 1 + 1) / 4)
    assert final.coverage == pytest.approx((1 + 0 + 1 + 4 / 5) / 4)
    assert report.repairs is not None
    assert report.repairs.passed_first == first.passed
    assert (report.repairs.repaired, report.repairs.mean_attempts) == (1, 2.0)


def test_failures_are_those_of_the_final_answers_in_every_band() -> None:
    report = report_on(recorded())
    kinds = {each.key.id: each.failure for each in report.failed_cases}
    assert kinds == {
        "given-up": RosterFailure.OVERLAP,
        "worse": RosterFailure.INCOMPLETE,
    }
    loose, normal = (
        report.all_runs.by_band[each] for each in (Band.LOOSE, Band.NORMAL)
    )
    assert loose.failures[RosterFailure.OVERLAP] == 1
    assert normal.failures[RosterFailure.INCOMPLETE] == 1
    assert (loose.passed.count, normal.passed.count) == (2, 0)


@pytest.mark.parametrize(
    "runs",
    [
        pytest.param([{}], id="no attempts"),
        pytest.param([{"attempts": ATTEMPTS}, {}], id="attempts in one run of two"),
    ],
)
def test_without_all_attempts_there_is_only_the_final_answer(
    runs: Sequence[Mapping[str, object]],
) -> None:
    cases = {"cases": RUN["cases"]}
    report = report_on(recorded(*({**cases, **run} for run in runs), meta=None))
    assert (report.first_attempt, report.repairs) == (None, None)
    assert report.runs[0] == report_on(recorded()).all_runs


def run_score(directory: Path, answers_file: bytes, *options: object) -> Result:
    write_roster_files(CASES, directory / "set")
    answers = directory / "answers.json"
    answers.write_bytes(answers_file)
    arguments = ("roster", "score", directory / "set" / "key.json", answers, *options)
    return CliRunner().invoke(app, [str(each) for each in arguments])


def test_score_quotes_every_attempt_of_a_failed_case(tmp_path: Path) -> None:
    result = run_score(tmp_path, recorded())
    assert result.exit_code == 0
    golden = GOLDEN / "roster_score_attempts.txt"
    assert result.stdout == golden.read_text(encoding="utf-8")
    # One of the replies has a line that looks like a line of the report.
    lines = result.stdout.splitlines()
    assert [line for line in lines if line.startswith("failures")] == [
        "failures: 1 overlap, 1 incomplete"
    ]


def test_runs_say_that_their_rates_are_for_the_final_answers(tmp_path: Path) -> None:
    text = run_score(tmp_path, recorded(RUN, RUN, meta=None)).stdout
    line = "run 2: passed 50%, lawful 75%, coverage 70.0%, all for the final answers"
    assert f"\n{line}\n" in text


def test_json_has_the_first_attempt_and_the_repairs(tmp_path: Path) -> None:
    result = run_score(tmp_path, recorded(), "--format", "json")
    report = json.loads(result.stdout)
    assert Repairs.model_validate(report["repairs"]).repaired == 1
    assert report["first_attempt"]["coverage"] == pytest.approx(3.75 / 4)
    assert report["failed_cases"][0]["attempts"] == ATTEMPTS["given-up"]


def test_tokens_of_all_attempts_are_priced_on_the_passing_cases(tmp_path: Path) -> None:
    prices = ("--price-in", 2, "--price-out", 10)
    text = run_score(tmp_path, recorded(), *prices).stdout
    assert "\ntokens per passing case: 4,500 in, 300 out\n" in text
    # (9000 * 2 + 600 * 10) / 1,000,000 for two passing cases.
    cost = "cost per passing case: 0.012000, at your prices of 2 in and 10 out"
    assert f"\n{cost} " in text

    without_tokens = {**RUN, "tokens": None}
    result = run_score(tmp_path / "b", recorded(without_tokens), *prices)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.endswith("has no token counts to price\n")
