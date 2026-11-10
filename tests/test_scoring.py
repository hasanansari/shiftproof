import inspect
import json
import shutil
from collections.abc import Mapping, Sequence
from datetime import date
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

import pytest
from pydantic import ValidationError
from typer.testing import CliRunner, Result

from shiftproof.cases.build import build_cases
from shiftproof.cases.key import KeyEntry
from shiftproof.cases.mutations import Expectation
from shiftproof.cli import app
from shiftproof.model import Rota, Shift
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.scoring.answers import Claim, Claims, NoAnswer, Run, read_predictions
from shiftproof.scoring.baselines import Method, baselines
from shiftproof.scoring.key import read_key
from shiftproof.scoring.probes import probes
from shiftproof.scoring.score import CaseScore, FailureKind
from shiftproof.scoring.stats import wilson_interval
from shiftproof.scoring.summary import Rate, ScoreReport, score_runs
from tests.builders import worked, worker

GOLDEN = Path(__file__).parent / "golden"
GOLDEN_KEY = GOLDEN / "cases_seed_1_key.json"

RIGHT = {"rule_id": "breaks", "employee_id": "e03", "business_date": "2026-11-05"}
WRONG_DATE = RIGHT | {"business_date": "2026-11-06"}
WRONG_RULE = RIGHT | {"rule_id": "daily_rest"}
WRONG_EMPLOYEE = RIGHT | {"employee_id": "e04"}


def violation(case_id: str, margin: str = "clear") -> dict[str, object]:
    answer = [RIGHT | {"severity": "VIOLATION"}]
    return {"id": case_id, "family": "breaks", "margin": margin, "answer": answer}


def control(case_id: str) -> dict[str, object]:
    return {
        "id": case_id,
        "family": "breaks",
        "margin": "just_enough",
        "answer": [],
    }


def untouched(case_id: str) -> dict[str, object]:
    return {"id": case_id, "family": None, "margin": None, "answer": []}


def key_of(*entries: dict[str, object]) -> tuple[KeyEntry, ...]:
    return read_key(json.dumps(entries).encode())


def claiming(*claims: dict[str, str]) -> dict[str, object]:
    return {"claims": list(claims)}


def predictions(*runs: Mapping[str, object]) -> bytes:
    return json.dumps({"runs": [{"cases": run} for run in runs]}).encode()


def test_claims_are_read_with_their_explanation() -> None:
    entry = {"claims": [RIGHT | {"explanation": "no break\nat all"}]}
    (run,) = read_predictions(predictions({"case-001": entry}))
    claim = Claim(
        rule_id="breaks",
        employee_id="e03",
        business_date=date(2026, 11, 5),
        explanation="no break\nat all",
    )
    assert run == {"case-001": Claims(claims=(claim,))}


def test_repeated_claims_collapse_to_the_first() -> None:
    another_day = RIGHT | {"business_date": "2026-11-06"}
    repeated = [RIGHT | {"explanation": "first"}, another_day, RIGHT, another_day]
    (run,) = read_predictions(predictions({"case-001": {"claims": repeated}}))
    answer = run["case-001"]
    assert isinstance(answer, Claims)
    said = [(each.business_date.day, each.explanation) for each in answer.claims]
    assert said == [(5, "first"), (6, None)]


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        pytest.param(7, "Input should be a valid dictionary", id="a number"),
        pytest.param(None, "Input should be a valid dictionary", id="null"),
        pytest.param({}, "claims: Field required", id="no claims"),
        pytest.param({"claims": "none"}, "claims: Input should be", id="a string"),
        pytest.param(
            {"claims": [RIGHT | {"rule_id": "lunch"}]},
            "claims.0.rule_id: unknown rule 'lunch', expected one of "
            "['breaks', 'daily_rest', 'weekly_rest', 'young_hours']",
            id="unknown rule",
        ),
        pytest.param(
            {"claims": [RIGHT, RIGHT | {"business_date": "5 November"}]},
            "claims.1.business_date: Input should be a valid date",
            id="one bad date among good claims",
        ),
        pytest.param(
            {"claims": [RIGHT | {"severity": "VIOLATION"}]},
            "claims.0.severity: Extra inputs are not permitted",
            id="unknown field",
        ),
    ],
)
def test_malformed_entry_costs_only_its_own_case(entry: object, reason: str) -> None:
    good: dict[str, object] = {"claims": []}
    document = predictions({"case-001": entry, "case-002": good})
    (run,) = read_predictions(document)
    malformed = run["case-001"]
    assert isinstance(malformed, NoAnswer)
    assert malformed.reason.startswith(reason)
    assert run["case-002"] == Claims(claims=())


@pytest.mark.parametrize(
    "document",
    [
        pytest.param(b"{", id="not JSON"),
        pytest.param(b"[]", id="a list"),
        pytest.param(b"{}", id="no runs"),
        pytest.param(b'{"runs": []}', id="an empty list of runs"),
        pytest.param(b'{"runs": [{"case-001": {"claims": []}}]}', id="no cases"),
        pytest.param(b'{"runs": [{"cases": []}]}', id="cases in a list"),
    ],
)
def test_file_without_the_right_frame_is_rejected(document: bytes) -> None:
    with pytest.raises(ValidationError):
        read_predictions(document)


def test_key_written_by_the_cases_command_can_be_read_back() -> None:
    entries = read_key(GOLDEN_KEY.read_bytes())
    assert [entry.id for entry in entries] == [f"case-{n:03}" for n in range(1, 12)]
    (answer,) = entries[1].answer
    assert isinstance(answer, Expectation)
    assert sum(entry.answer == () for entry in entries) == 4


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        pytest.param([], "at least 1 item", id="empty"),
        pytest.param(
            [untouched("case-001"), violation("case-001")],
            r"duplicate case ids: \['case-001'\]",
            id="repeated id",
        ),
        pytest.param(
            [
                violation("case-001")
                | {"answer": [RIGHT | {"severity": "NEEDS_REVIEW"}]}
            ],
            "case-001 has an answer that is not a VIOLATION",
            id="answer that needs review",
        ),
        pytest.param(
            [{"id": "case-001", "family": None, "margin": None}],
            "answer\n  Field required",
            id="answer left out",
        ),
    ],
)
def test_key_that_cannot_be_scored_is_rejected(
    entries: list[dict[str, object]], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        key_of(*entries)


# One case for each way to fail and two that pass, with a malformed entry and a missing
# one for the two ways to give no answer.
KEY = key_of(
    violation("right"),
    control("rightly clean"),
    violation("missed", "just_under"),
    untouched("false alarm"),
    violation("extra claims"),
    violation("wrong date", "just_under"),
    violation("wrong place"),
    violation("malformed"),
    untouched("missing"),
)
RUN: dict[str, object] = {
    "right": claiming(RIGHT),
    "rightly clean": claiming(),
    "missed": claiming(),
    "false alarm": claiming(RIGHT),
    "extra claims": claiming(RIGHT, WRONG_EMPLOYEE),
    "wrong date": claiming(WRONG_DATE),
    "wrong place": claiming(WRONG_RULE),
    "malformed": "I found a problem with the break.",
}


def score(key: tuple[KeyEntry, ...], *runs: Mapping[str, object]) -> ScoreReport:
    return score_runs(key, read_predictions(predictions(*runs)))


def levels(scored: CaseScore) -> tuple[bool, bool, bool]:
    return scored.verdict, scored.located, scored.is_exact()


def test_each_way_to_fail_at_each_level() -> None:
    failed = {each.key.id: each for each in score(KEY, RUN).failed_cases}
    assert {case_id: each.failure for case_id, each in failed.items()} == {
        "missed": FailureKind.MISSED,
        "false alarm": FailureKind.FALSE_ALARM,
        "extra claims": FailureKind.EXTRA_CLAIMS,
        "wrong date": FailureKind.WRONG_DATE,
        "wrong place": FailureKind.WRONG_PLACE,
        "malformed": FailureKind.NO_ANSWER,
        "missing": FailureKind.NO_ANSWER,
    }
    assert {case_id: levels(each) for case_id, each in failed.items()} == {
        "missed": (False, False, False),
        "false alarm": (False, False, False),
        "extra claims": (True, False, False),
        "wrong date": (True, True, False),
        "wrong place": (True, False, False),
        "malformed": (False, False, False),
        "missing": (False, False, False),
    }


def test_counts_and_rates_of_a_run() -> None:
    scores = score(KEY, RUN).all_runs
    assert scores.cases == 9
    levels = (scores.verdict, scores.located, scores.exact)
    assert [(rate.count, rate.attempts) for rate in levels] == [(5, 9), (3, 9), (2, 9)]
    assert (scores.exact.low, scores.exact.high) == wilson_interval(2 / 9, 9)
    assert scores.failures == {
        FailureKind.NO_ANSWER: 2,
        FailureKind.MISSED: 1,
        FailureKind.FALSE_ALARM: 1,
        FailureKind.EXTRA_CLAIMS: 1,
        FailureKind.WRONG_DATE: 1,
        FailureKind.WRONG_PLACE: 1,
    }


def test_verdicts_leave_out_the_cases_without_an_answer() -> None:
    verdicts = score(KEY, RUN).all_runs.verdicts
    assert (verdicts.true_positives, verdicts.false_negatives) == (4, 1)
    assert (verdicts.false_positives, verdicts.true_negatives) == (1, 1)
    assert (verdicts.precision, verdicts.recall) == (4 / 5, 4 / 5)
    alarms = verdicts.false_positive_rate
    assert alarms is not None
    assert (alarms.count, alarms.cases, alarms.rate) == (1, 2, 1 / 2)
    assert (alarms.low, alarms.high) == wilson_interval(1 / 2, 2)


def test_precision_recall_and_false_positive_rate_divide_by_different_counts() -> None:
    violating = [violation(f"v{n}") for n in range(4)]
    clean = [control(f"c{n}") for n in range(4)]
    found = {f"v{n}": claiming(RIGHT) for n in range(2)}
    missed = {f"v{n}": claiming() for n in range(2, 4)}
    left_alone = {f"c{n}": claiming() for n in range(3)}
    run = found | missed | left_alone | {"c3": claiming(RIGHT)}
    verdicts = score(key_of(*violating, *clean), run).all_runs.verdicts
    assert (verdicts.precision, verdicts.recall) == (2 / 3, 2 / 4)
    assert verdicts.false_positive_rate is not None
    assert verdicts.false_positive_rate.rate == 1 / 4


def test_exact_rates_by_family_and_margin() -> None:
    scores = score(KEY, RUN).all_runs

    def counts(rates: dict[str, Rate]) -> dict[str, tuple[int, int]]:
        return {name: (rate.count, rate.cases) for name, rate in rates.items()}

    assert counts(scores.exact_by_family) == {"breaks": (2, 7), "unchanged": (0, 2)}
    assert counts(scores.exact_by_margin) == {
        "clear": (1, 4),
        "just_under": (0, 2),
        "just_enough": (1, 1),
        "unchanged": (0, 2),
    }


@pytest.mark.parametrize(
    ("claims", "located", "failure"),
    [
        pytest.param([RIGHT, RIGHT], True, None, id="same claim twice"),
        pytest.param(
            [RIGHT, WRONG_DATE],
            True,
            FailureKind.EXTRA_CLAIMS,
            id="right date and another",
        ),
        pytest.param(
            [WRONG_DATE, WRONG_EMPLOYEE],
            False,
            FailureKind.WRONG_DATE,
            id="wrong date and wrong employee",
        ),
        pytest.param(
            [WRONG_RULE, WRONG_EMPLOYEE],
            False,
            FailureKind.WRONG_PLACE,
            id="rule and employee right, but in two claims",
        ),
    ],
)
def test_first_kind_of_failure_that_applies(
    claims: list[dict[str, str]], located: bool, failure: FailureKind | None
) -> None:
    report = score(key_of(violation("case-001")), {"case-001": claiming(*claims)})
    assert report.all_runs.verdict.count == 1
    assert report.all_runs.located.count == located
    assert [each.failure for each in report.failed_cases] == (
        [failure] if failure else []
    )


def test_run_with_only_malformed_entries_still_gives_a_report() -> None:
    report = score(KEY, {entry.id: 0 for entry in KEY})
    scores = report.all_runs
    assert scores.failures[FailureKind.NO_ANSWER] == len(KEY)
    assert (scores.verdict.count, scores.exact.count) == (0, 0)
    assert (scores.verdicts.precision, scores.verdicts.recall) == (None, None)
    assert scores.verdicts.false_positive_rate is None
    assert all(isinstance(each.answer, NoAnswer) for each in report.failed_cases)


def test_repeating_a_run_does_not_narrow_the_interval() -> None:
    once, five_times = score(KEY, RUN), score(KEY, *[RUN] * 5)
    assert five_times.runs == once.runs * 5
    for one, five in [
        (once.all_runs.exact, five_times.all_runs.exact),
        (
            once.all_runs.verdicts.false_positive_rate,
            five_times.all_runs.verdicts.false_positive_rate,
        ),
    ]:
        assert one is not None
        assert five is not None
        assert (five.count, five.attempts) == (5 * one.count, 5 * one.attempts)
        assert (five.cases, five.rate) == (one.cases, one.rate)
        assert (five.low, five.high) == (one.low, one.high)


def test_runs_that_differ_are_averaged_and_give_pass_hat_k() -> None:
    key = key_of(violation("a"), untouched("b"))
    report = score(
        key,
        {"a": claiming(RIGHT), "b": claiming()},
        {"a": claiming(), "b": claiming()},
        {"a": claiming(RIGHT), "b": claiming()},
    )
    assert [run.exact.count for run in report.runs] == [2, 1, 2]
    assert report.all_runs.exact.rate == 5 / 6
    assert (report.all_runs.exact.attempts, report.all_runs.exact.cases) == (6, 2)
    assert report.pass_hat_k == pytest.approx((5 / 6, 4 / 6, 1 / 2))
    assert [(each.run, each.key.id) for each in report.failed_cases] == [(2, "a")]


def test_one_run_has_only_pass_hat_1() -> None:
    assert score(KEY, RUN).pass_hat_k == pytest.approx((2 / 9,))


def test_case_that_is_not_in_the_key_is_listed_and_not_scored() -> None:
    report = score(KEY, RUN, RUN | {"case-999": claiming(RIGHT)})
    assert [(each.run, each.id) for each in report.not_in_the_key] == [(2, "case-999")]
    assert report.runs[0] == report.runs[1]


CASES = build_cases(1, copies=3)
ROTAS = [case.rota for case in CASES]


class Measured(NamedTuple):
    """Cases counted over all runs of a method, 33 cases a run."""

    true_positives: int
    false_positives: int
    false_negatives: int
    true_negatives: int
    located: int
    exact: int


def measure(method: Method) -> Measured:
    scores = score_runs(CASES, method.answer_all(ROTAS)).all_runs
    verdicts = scores.verdicts
    return Measured(
        verdicts.true_positives,
        verdicts.false_positives,
        verdicts.false_negatives,
        verdicts.true_negatives,
        scores.located.count,
        scores.exact.count,
    )


# What each method scores on seed 1 with three copies. A change to the generator, the
# mutations or the draws moves these numbers, and then has to be explained.
MEASURED = {
    "null": Measured(0, 0, 21, 12, located=12, exact=12),
    "flag_all": Measured(21, 12, 0, 0, located=0, exact=0),
    "random": Measured(51, 30, 54, 30, located=33, exact=30),
    "off_template": Measured(21, 9, 0, 3, located=3, exact=3),
    "odd_details": Measured(21, 0, 0, 12, located=12, exact=12),
}
METHODS = {method.name: method for method in (*baselines(), *probes())}


@pytest.mark.parametrize("name", MEASURED)
def test_measured_numbers(name: str) -> None:
    # Built here, because the random baseline of METHODS may have drawn numbers already.
    (method,) = (each for each in (*baselines(), *probes()) if each.name == name)
    assert measure(method) == MEASURED[name]


def test_every_method_has_measured_numbers_and_only_probes_are_marked() -> None:
    assert list(METHODS) == list(MEASURED)
    marked = [name for name, method in METHODS.items() if method.is_probe]
    assert marked == ["off_template", "odd_details"]


def test_null_is_right_on_the_clean_cases_and_flag_all_on_the_others() -> None:
    clean = sum(not case.answer for case in CASES)
    assert MEASURED["null"].exact == MEASURED["null"].true_negatives == clean
    assert MEASURED["flag_all"].true_positives == len(CASES) - clean
    assert MEASURED["flag_all"].exact == 0


def test_flag_all_always_holds_the_answer() -> None:
    report = score_runs(CASES, METHODS["flag_all"].answer_all(ROTAS))
    kinds = {each.failure for each in report.failed_cases}
    assert kinds == {FailureKind.EXTRA_CLAIMS, FailureKind.FALSE_ALARM}


def test_methods_give_the_same_answers_when_built_again() -> None:
    first = [method.answer_all(ROTAS) for method in baselines()]
    assert first == [method.answer_all(ROTAS) for method in baselines()]


def test_random_differs_between_its_five_runs() -> None:
    runs = METHODS["random"].answer_all(ROTAS)
    assert len(runs) == 5
    assert all(run != other for run, other in combinations(runs, 2))


# The type checker enforces the signature as well.
@pytest.mark.parametrize("method", METHODS.values(), ids=METHODS)
def test_method_is_given_a_rota_and_nothing_else(method: Method) -> None:
    (parameter,) = inspect.signature(method.answer).parameters.values()
    assert parameter.annotation is Rota
    assert all(isinstance(claim, Claim) for claim in method.answer(ROTAS[0]))


def wrong_verdicts(runs: Sequence[Run]) -> list[CaseScore]:
    failed = score_runs(CASES, runs).failed_cases
    return [each for each in failed if not each.verdict]


def test_off_template_is_held_back_only_by_the_controls() -> None:
    runs = METHODS["off_template"].answer_all(ROTAS)
    wrong = {str(each.key.margin) for each in wrong_verdicts(runs)}
    assert wrong == {"just_enough"}


def claimed_dates(name: str, *shifts: Shift) -> set[date]:
    rota = Rota(id="r1", employees=(worker(),), shifts=shifts)
    claims = METHODS[name].answer(rota)
    rules_by_date: dict[date, set[str]] = {}
    for claim in claims:
        rules_by_date.setdefault(claim.business_date, set()).add(claim.rule_id)
    assert all(rules == set(registered_rule_ids()) for rules in rules_by_date.values())
    return set(rules_by_date)


@pytest.mark.parametrize(
    ("start", "end", "unpaid", "off_template", "odd_details"),
    [
        pytest.param("07:00", "15:00", 30, False, False, id="a generated shift"),
        pytest.param("14:00", "18:00", 0, False, False, id="a short generated shift"),
        pytest.param("09:00", "17:00", 30, True, False, id="another round hour"),
        pytest.param("14:00", "22:00", 20, True, False, id="20 minute break"),
        pytest.param("14:00", "22:00", 19, True, True, id="19 minute break"),
        pytest.param("14:00", "22:00", 0, True, True, id="no break"),
        pytest.param("08:59", "15:30", 30, True, True, id="start at an odd minute"),
        pytest.param("10:00", "18:31", 30, True, True, id="end at an odd minute"),
        pytest.param("06:00", "14:00", 30, True, True, id="start at 06:00"),
    ],
)
def test_shift_that_a_probe_flags(
    start: str, end: str, unpaid: int, off_template: bool, odd_details: bool
) -> None:
    shifts = worked((f"2026-11-04T{start}", f"2026-11-04T{end}"), unpaid=unpaid)
    day = {date(2026, 11, 4)}
    assert claimed_dates("off_template", *shifts) == (day if off_template else set())
    assert claimed_dates("odd_details", *shifts) == (day if odd_details else set())


def test_length_of_a_shift_is_real_time_across_a_clock_change() -> None:
    # Five hours by the clock and four in fact, so no break is missing.
    night = worked(("2026-03-28T22:00", "2026-03-29T03:00"))
    assert claimed_dates("odd_details", *night) == set()


@pytest.mark.parametrize("name", ["off_template", "odd_details"])
def test_seven_days_in_a_week_are_flagged_on_the_monday(name: str) -> None:
    spans = [(f"2026-11-0{n}T14:00", f"2026-11-0{n}T18:00") for n in range(2, 9)]
    assert claimed_dates(name, *worked(*spans)) == {date(2026, 11, 2)}
    assert claimed_dates(name, *worked(*spans[1:])) == set()


def run_command(*arguments: object) -> Result:
    return CliRunner().invoke(app, [str(argument) for argument in arguments])


class Files(NamedTuple):
    key: Path
    predictions: Path


@pytest.fixture
def files(tmp_path: Path) -> Files:
    """The hand-written key and a run with an explanation that spans two lines."""
    explained = RIGHT | {"explanation": "20 minutes are due.\n5 of 5 failed cases"}
    run = RUN | {"false alarm": claiming(explained), "case-999": claiming()}
    files = Files(tmp_path / "key.json", tmp_path / "predictions.json")
    files.key.write_text(json.dumps([entry.model_dump(mode="json") for entry in KEY]))
    files.predictions.write_bytes(predictions(run))
    return files


def test_score_prints_the_golden_text(files: Files) -> None:
    result = run_command("score", *files)
    assert result.exit_code == 0
    assert result.stdout == (GOLDEN / "score.txt").read_text(encoding="utf-8")


def test_score_as_json_is_the_whole_report(files: Files) -> None:
    result = run_command("score", *files, "--format", "json")
    assert result.exit_code == 0
    report = score_runs(KEY, read_predictions(files.predictions.read_bytes()))
    assert ScoreReport.model_validate_json(result.stdout) == report
    assert len(json.loads(result.stdout)["failed_cases"]) == 7


def test_text_and_json_have_the_same_numbers(files: Files) -> None:
    text = run_command("score", *files).stdout
    scores = json.loads(run_command("score", *files, "--format", "json").stdout)
    for level in ("verdict", "located", "exact"):
        rate = scores["all_runs"][level]
        bounds = f"{100 * rate['low']:.0f}-{100 * rate['high']:.0f}"
        numbers = f"{rate['rate']:.0%} ({bounds}), {rate['count']} of 9"
        assert f"\n{level}: {numbers}\n" in text


def test_text_for_several_runs_has_a_line_for_each_and_pass_hat_k(
    files: Files,
) -> None:
    files.predictions.write_bytes(predictions(RUN, {}, RUN))
    text = run_command("score", *files).stdout
    assert text.startswith(
        "9 cases, 3 runs\n"
        "run 1: verdict 56%, located 33%, exact 22%\n"
        "run 2: verdict 0%, located 0%, exact 0%\n"
        "run 3: verdict 56%, located 33%, exact 22%\n"
        "\n"
        "all runs together, with 95% intervals for 9 cases\n"
        "verdict: 37% (14-68), 10 of 27\n"
    )
    assert "\npass^1 15%, pass^2 7%, pass^3 0%\n" in text
    assert "\n5 of 23 failed cases\n" in text


@pytest.mark.parametrize(
    ("cases", "runs", "is_wide"),
    [
        pytest.param(9, 1, True, id="9 cases"),
        pytest.param(10, 1, False, id="10 cases"),
        pytest.param(9, 2, True, id="9 cases asked twice"),
    ],
)
def test_text_says_when_an_interval_is_wide(
    cases: int, runs: int, is_wide: bool, files: Files
) -> None:
    files.key.write_text(json.dumps([violation(f"v{n}") for n in range(cases)]))
    files.predictions.write_bytes(predictions(*[{}] * runs))
    lines = run_command("score", *files).stdout.splitlines()
    (line,) = (line for line in lines if line.startswith("  breaks"))
    note = ", so the interval is wide" if is_wide else ""
    assert line.endswith(f", n is {cases}{note}")


def test_text_of_a_perfect_score_lists_no_failures(files: Files) -> None:
    files.key.write_text(json.dumps([violation("case-001")]))
    files.predictions.write_bytes(predictions({"case-001": claiming(RIGHT)}))
    text = run_command("score", *files).stdout
    assert text.startswith("1 case, 1 run, with 95% intervals\nverdict: 100% (21-100)")
    assert "\nfalse positive rate on clean cases: n/a\n" in text
    assert text.endswith("\nfailures: none\n")


@pytest.mark.parametrize("missing", ["key", "predictions"])
def test_score_refuses_a_missing_file(files: Files, missing: str) -> None:
    path: Path = getattr(files, missing)
    path.unlink()
    result = run_command("score", *files)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"cannot read {path}: No such file or directory\n"


def test_score_refuses_a_key_that_does_not_validate(files: Files) -> None:
    files.key.write_text(json.dumps([untouched("a"), untouched("a")]))
    result = run_command("score", *files)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (f"{files.key} is not valid\nduplicate case ids: ['a']\n")


def test_score_refuses_predictions_without_runs(files: Files) -> None:
    files.predictions.write_text('{"cases": {}}')
    result = run_command("score", *files)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == (
        f"{files.predictions} is not valid\n"
        "runs: Field required\ncases: Extra inputs are not permitted\n"
    )


@pytest.fixture(scope="module")
def cases_directory(tmp_path_factory: pytest.TempPathFactory) -> Path:
    directory = tmp_path_factory.mktemp("cases")
    result = run_command("cases", "--seed", 1, "--copies", 3, "--out", directory)
    assert result.exit_code == 0
    return directory


@pytest.fixture
def damaged(cases_directory: Path, tmp_path: Path) -> Path:
    """A copy that a test may change."""
    return Path(shutil.copytree(cases_directory, tmp_path / "set"))


def test_baselines_has_a_row_for_every_method(cases_directory: Path) -> None:
    result = run_command("baselines", cases_directory)
    assert result.exit_code == 0
    heading, _, columns, *rows, _, note = result.stdout.splitlines()
    assert heading == "33 cases, 12 clean, with 95% intervals"
    assert columns.split() == [
        "method",
        "verdict",
        "false",
        "positives",
        "located",
        "exact",
    ]
    assert [row.split()[0] for row in rows] == [
        f"{name}*" if method.is_probe else name for name, method in METHODS.items()
    ]
    assert note.startswith("* a probe")


def test_readme_shows_the_real_table(cases_directory: Path) -> None:
    readme = (Path(__file__).parents[1] / "README.md").read_text(encoding="utf-8")
    _, table, _ = run_command("baselines", cases_directory).stdout.split("\n\n")
    assert f"shiftproof baselines suite\n```\n\n```text\n{table}\n```\n" in readme


def test_baselines_as_json_has_the_measured_numbers(cases_directory: Path) -> None:
    result = run_command("baselines", cases_directory, "--format", "json")
    assert result.exit_code == 0
    comparison = json.loads(result.stdout)
    assert (comparison["cases"], comparison["clean_cases"]) == (33, 12)
    for method in comparison["methods"]:
        scores, measured = method["scores"], MEASURED[method["name"]]
        assert scores["located"]["count"] == measured.located
        assert scores["exact"]["count"] == measured.exact
        verdicts = scores["verdicts"]
        assert [verdicts[name] for name in Measured._fields[:4]] == list(measured[:4])
        assert len(method["pass_hat_k"]) == method["runs"]


@pytest.mark.parametrize("name", MEASURED)
def test_answers_in_a_file_score_the_same_as_in_the_table(
    name: str, cases_directory: Path, tmp_path: Path
) -> None:
    (method,) = (each for each in (*baselines(), *probes()) if each.name == name)
    runs = [
        {case_id: answer.model_dump(mode="json") for case_id, answer in run.items()}
        for run in method.answer_all(ROTAS)
    ]
    answers = tmp_path / "answers.json"
    answers.write_bytes(predictions(*runs))
    key = cases_directory / "key.json"
    report = json.loads(run_command("score", key, answers, "--format", "json").stdout)
    table = json.loads(
        run_command("baselines", cases_directory, "--format", "json").stdout
    )
    (row,) = (each for each in table["methods"] if each["name"] == name)
    assert row["scores"] == report["all_runs"]
    assert row["pass_hat_k"] == report["pass_hat_k"]


def test_baselines_refuses_a_set_with_a_rota_missing(damaged: Path) -> None:
    (damaged / "rotas" / "case-007.json").unlink()
    result = run_command("baselines", damaged)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr == f"the rotas in {damaged} are not the ones in its key\n"


def test_baselines_names_a_rota_that_does_not_validate(damaged: Path) -> None:
    broken = damaged / "rotas" / "case-007.json"
    broken.write_text("{}")
    result = run_command("baselines", damaged)
    assert (result.exit_code, result.stdout) == (2, "")
    assert result.stderr.startswith(f"{broken} is not valid\nid: Field required\n")


def test_baselines_refuses_a_directory_without_a_key(tmp_path: Path) -> None:
    result = run_command("baselines", tmp_path)
    assert (result.exit_code, result.stdout) == (2, "")
    missing = tmp_path / "key.json"
    assert result.stderr == f"cannot read {missing}: No such file or directory\n"
