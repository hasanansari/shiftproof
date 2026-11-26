"""The size of a run, worked out by hand for three prompts of a known length."""

import pytest

from shiftproof.case_set import Suite
from shiftproof.dry_run.estimate import estimated_tokens
from shiftproof.dry_run.forecast import (
    FirstAttempts,
    Forecast,
    Guesses,
    Outcome,
    PlannedRun,
    TextSize,
    forecast,
)
from shiftproof.scoring.answers import RulesMode, Tokens
from shiftproof.scoring.attempts import MetaWithAttempts
from shiftproof.scoring.usage import Prices

PROMPTS = ["x" * 40, "x" * 10, "x" * 21]
GUESSES = Guesses(answer=100, feedback=50)


@pytest.mark.parametrize(
    ("text", "tokens"), [("", 0), ("a", 1), ("ab", 1), ("abc", 2), ("a b\n" * 25, 50)]
)
def test_two_characters_are_taken_for_one_token(text: str, tokens: int) -> None:
    assert estimated_tokens(text) == tokens


def test_the_guesses_are_600_and_300_unless_someone_knows_better() -> None:
    assert Guesses() == (600, 300)


def planned(
    suite: Suite, attempts: int | None, epochs: int = 1, prices: Prices | None = None
) -> Forecast:
    meta = MetaWithAttempts(
        model="maker/name",
        prompt_version="v1",
        rules=RulesMode.GIVEN,
        epochs=epochs,
        cases=len(PROMPTS),
        attempts=attempts,
    )
    return forecast(PlannedRun(suite, meta, PROMPTS), GUESSES, prices)


def test_the_three_prompts_are_measured_in_order_of_length() -> None:
    assert planned(Suite.C, attempts=3, epochs=2).first_attempts == FirstAttempts(
        shortest=TextSize(10, 5),
        median=TextSize(21, 11),
        longest=TextSize(40, 20),
        all_calls=TextSize(2 * 71, 2 * 36),
    )


def test_the_median_of_an_even_number_of_prompts_is_one_of_them() -> None:
    meta = planned(Suite.A, None).run.meta.model_copy(update={"cases": 2})
    run = PlannedRun(Suite.A, meta, PROMPTS[:2])
    assert forecast(run, GUESSES, None).first_attempts.median == TextSize(10, 5)


def test_suite_a_sends_each_prompt_once() -> None:
    outcome = planned(Suite.A, attempts=None, epochs=2)
    # 2 epochs of 5 + 11 + 20 tokens, and 6 answers of 100.
    assert outcome.one_attempt_each == Outcome(6, Tokens(input=72, output=600), None)
    assert outcome.every_attempt_used is None


def test_suite_b_sends_the_conversation_again_with_each_attempt() -> None:
    outcome = planned(Suite.B, attempts=3, epochs=2)
    assert outcome.one_attempt_each == Outcome(6, Tokens(input=72, output=600), None)
    # The prompts go out 3 times, which is 216. Each of the 6 conversations sends an
    # answer and its feedback, 150, once with attempt 2 and two of them with attempt 3.
    assert outcome.every_attempt_used == Outcome(
        18, Tokens(input=216 + 6 * (150 + 300), output=1800), None
    )


def test_suite_c_with_two_attempts_sends_one_answer_back() -> None:
    outcome = planned(Suite.C, attempts=2)
    assert outcome.one_attempt_each == Outcome(3, Tokens(input=36, output=300), None)
    assert outcome.every_attempt_used == Outcome(
        6, Tokens(input=72 + 3 * 150, output=600), None
    )


def test_a_single_attempt_leaves_nothing_to_send_again() -> None:
    outcome = planned(Suite.C, attempts=1, epochs=2)
    assert outcome.every_attempt_used == outcome.one_attempt_each


def test_the_cost_is_worked_out_for_both_outcomes() -> None:
    outcome = planned(Suite.B, attempts=3, epochs=2, prices=Prices(input=2, output=10))
    assert outcome.every_attempt_used is not None
    # 72 in and 600 out, then 2,916 in and 1,800 out, by the million.
    assert outcome.one_attempt_each.cost == pytest.approx(0.006144)
    assert outcome.every_attempt_used.cost == pytest.approx(0.023832)
