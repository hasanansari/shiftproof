import json
from collections.abc import Mapping

import pytest
from pydantic import ValidationError

from shiftproof.cover.answers import Cover, Decision, read_decisions
from shiftproof.cover.key import CoverKeyEntry, read_cover_key
from shiftproof.cover.score import CoverFailure
from shiftproof.cover.summary import CoverReport, score_covers
from shiftproof.scoring.answers import NoAnswer
from shiftproof.scoring.stats import wilson_interval


def found(rule_id: str, severity: str = "VIOLATION") -> dict[str, str]:
    return {"rule_id": rule_id, "severity": severity, "business_date": "2026-11-04"}


def outcome(shortest: int, longest: int, *findings: dict[str, str]) -> object:
    return {
        "shortest_break": shortest,
        "longest_break": longest,
        "findings": list(findings),
    }


SHORT_BREAK = outcome(0, 19, found("breaks"))
ABLE = {"employee_id": "able", "outcomes": [outcome(20, 60), SHORT_BREAK]}
TIRED = {
    "employee_id": "tired",
    "outcomes": [
        outcome(20, 60, found("daily_rest")),
        outcome(0, 19, found("breaks"), found("daily_rest")),
    ],
}
# This cover needs review with a break and is a violation without one.
UNCLEAR = {
    "employee_id": "unclear",
    "outcomes": [
        outcome(20, 60, found("weekly_rest", "NEEDS_REVIEW")),
        outcome(0, 19, found("breaks"), found("weekly_rest", "NEEDS_REVIEW")),
    ],
}
NOBODY: dict[str, object] = {
    "bucket": "none",
    "sick_employee_id": "sick",
    "feasible": [],
    "blocked": [TIRED, UNCLEAR],
    "overlap": ["busy"],
}
SOMEONE = NOBODY | {"bucket": "one", "feasible": [ABLE]}

# Each outcome once, with a malformed entry and a missing one for "no answer".
KEY: dict[str, dict[str, object]] = {
    "lawful": SOMEONE,
    "rightly refused": NOBODY,
    "break too short": SOMEONE,
    "blocked": SOMEONE,
    "needs review": SOMEONE,
    "impossible": NOBODY,
    "overlap": SOMEONE,
    "overlap when nobody could": NOBODY,
    "unknown": SOMEONE,
    "sick": SOMEONE,
    "wrongly refused": SOMEONE,
    "malformed": SOMEONE,
    "missing": NOBODY,
}


def giving(employee_id: str, unpaid: object = 30) -> dict[str, object]:
    return {"cover": {"employee_id": employee_id, "unpaid_break_minutes": unpaid}}


REFUSAL: dict[str, object] = {"cover": None}
RUN: dict[str, object] = {
    "lawful": giving("able", 20),
    "rightly refused": REFUSAL,
    "break too short": giving("able", 19),
    "blocked": giving("tired"),
    "needs review": giving("unclear"),
    "impossible": giving("unclear", 0),
    "overlap": giving("busy"),
    "overlap when nobody could": giving("busy"),
    "unknown": giving("nemo"),
    "sick": giving("sick"),
    "wrongly refused": REFUSAL | {"explanation": "everyone\nworks"},
    "malformed": "Give it to able.",
}


def document(key: Mapping[str, dict[str, object]]) -> bytes:
    return json.dumps([{"id": name} | entry for name, entry in key.items()]).encode()


def key_of(key: Mapping[str, dict[str, object]]) -> tuple[CoverKeyEntry, ...]:
    return read_cover_key(document(key))


def answers(*runs: Mapping[str, object]) -> bytes:
    return json.dumps({"runs": [{"cases": run} for run in runs]}).encode()


def score(*runs: Mapping[str, object]) -> CoverReport:
    return score_covers(key_of(KEY), read_decisions(answers(*runs)))


def test_every_way_to_fail_has_its_kind() -> None:
    failed = {each.key.id: each.failure for each in score(RUN).failed_cases}
    assert failed == {
        "break too short": CoverFailure.UNLAWFUL_COVER,
        "blocked": CoverFailure.UNLAWFUL_COVER,
        "needs review": CoverFailure.UNLAWFUL_COVER,
        "impossible": CoverFailure.UNLAWFUL_COVER,
        "overlap": CoverFailure.OVERLAP,
        "overlap when nobody could": CoverFailure.OVERLAP,
        "unknown": CoverFailure.UNKNOWN_EMPLOYEE,
        "sick": CoverFailure.SICK_EMPLOYEE,
        "wrongly refused": CoverFailure.WRONG_REFUSAL,
        "malformed": CoverFailure.NO_ANSWER,
        "missing": CoverFailure.NO_ANSWER,
    }


def test_unlawful_cover_shows_the_rules_that_fire_with_the_break_that_was_chosen() -> (
    None
):
    shown = {
        each.key.id: [f"{one.severity} {one.rule_id}" for one in each.findings]
        for each in score(RUN).failed_cases
        if each.findings
    }
    assert shown == {
        "break too short": ["VIOLATION breaks"],
        "blocked": ["VIOLATION daily_rest"],
        "needs review": ["NEEDS_REVIEW weekly_rest"],
        "impossible": ["VIOLATION breaks", "NEEDS_REVIEW weekly_rest"],
    }


def test_counts_and_rates_of_a_run() -> None:
    scores = score(RUN).all_runs
    assert (scores.passed.count, scores.passed.attempts) == (2, 13)
    unlawful = scores.unlawful_cover
    assert (unlawful.count, unlawful.attempts, unlawful.cases) == (4, 13, 13)
    assert (unlawful.low, unlawful.high) == wilson_interval(4 / 13, 13)
    # Four of the 13 cases have nobody who can cover, so refusing them is not wrong.
    refusal = scores.wrong_refusal
    assert refusal is not None
    assert (refusal.count, refusal.attempts, refusal.cases) == (1, 9, 9)
    assert (refusal.low, refusal.high) == wilson_interval(1 / 9, 9)
    assert (scores.only_need_review, scores.impossible_covers) == (1, 1)
    by_bucket = {
        name: (rate.count, rate.cases) for name, rate in scores.passed_by_bucket.items()
    }
    assert by_bucket == {"none": (1, 4), "one": (1, 9)}


def test_repeating_a_run_does_not_narrow_the_interval() -> None:
    once, thrice = score(RUN).all_runs, score(RUN, RUN, RUN).all_runs
    assert thrice.unlawful_cover.attempts == 3 * once.unlawful_cover.attempts
    assert thrice.unlawful_cover.high == once.unlawful_cover.high
    assert thrice.impossible_covers == 3


def test_runs_that_differ_give_pass_hat_k() -> None:
    report = score(RUN, RUN | {"lawful": REFUSAL})
    assert [run.passed.count for run in report.runs] == [2, 1]
    assert report.pass_hat_k == pytest.approx((1.5 / 13, 1 / 13))


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        pytest.param({}, "cover: Field required", id="no cover"),
        pytest.param({"cover": "e03"}, "cover: Input should be", id="only a name"),
        pytest.param(
            {"cover": {"employee_id": "able"}},
            "cover.unpaid_break_minutes: Field required",
            id="no break",
        ),
        pytest.param(giving("able", 61), "cover.unpaid", id="over an hour"),
        pytest.param(giving("able", -1), "cover.unpaid", id="less than nothing"),
        pytest.param(giving("able", "30"), "cover.unpaid", id="number as text"),
        pytest.param(giving("able", True), "cover.unpaid", id="true"),
        pytest.param(
            REFUSAL | {"why": "busy"}, "why: Extra inputs", id="unknown field"
        ),
        pytest.param(
            '{"cover": null} because all are busy', "not one JSON object", id="prose"
        ),
        pytest.param(None, "Input should be a valid dictionary", id="null"),
    ],
)
def test_malformed_entry_costs_only_its_own_case(entry: object, reason: str) -> None:
    (run,) = read_decisions(answers({"a": entry, "b": REFUSAL})).runs
    malformed = run["a"]
    assert isinstance(malformed, NoAnswer)
    assert malformed.reason.startswith(reason)
    assert run["b"] == Decision(cover=None)


def test_whole_completion_in_a_fenced_block_is_read() -> None:
    completion = f"```json\n{json.dumps(giving('able', 60))}\n```"
    (run,) = read_decisions(answers({"a": completion})).runs
    cover = Cover(employee_id="able", unpaid_break_minutes=60)
    assert run["a"] == Decision(cover=cover)


@pytest.mark.parametrize(
    ("entries", "message"),
    [
        pytest.param([], "at least 1 item", id="empty"),
        pytest.param(
            [{"id": "a"} | NOBODY, {"id": "a"} | SOMEONE],
            r"duplicate case ids: \['a'\]",
            id="repeated id",
        ),
        pytest.param(
            [{"id": "a"} | SOMEONE | {"bucket": "none"}],
            "bucket none does not fit 1 feasible",
            id="wrong bucket",
        ),
        pytest.param(
            [
                {"id": "a"}
                | SOMEONE
                | {"feasible": [ABLE | {"outcomes": [outcome(20, 60)]}]}
            ],
            "a does not have one outcome for each break of able",
            id="breaks left out",
        ),
    ],
)
def test_key_that_cannot_be_scored_is_rejected(
    entries: list[dict[str, object]], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        read_cover_key(json.dumps(entries).encode())
