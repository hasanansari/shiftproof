"""Works out how large a run is from its finished prompts, before a model is asked."""

from collections.abc import Sequence
from statistics import median_low
from typing import NamedTuple

from shiftproof.case_set import Suite
from shiftproof.dry_run.estimate import estimated_tokens
from shiftproof.scoring.answers import Meta, Tokens
from shiftproof.scoring.usage import Prices


class Guesses(NamedTuple):
    """Lengths in tokens that only a real run can tell."""

    answer: int = 600
    feedback: int = 300


class PlannedRun(NamedTuple):
    suite: Suite
    # What the answers file of this run would say about itself.
    meta: Meta
    # The first message of every case that would be asked.
    prompts: Sequence[str]

    def conversations(self) -> int:
        return self.meta.cases * self.meta.epochs


class TextSize(NamedTuple):
    characters: int
    tokens: int


class FirstAttempts(NamedTuple):
    shortest: TextSize
    median: TextSize
    longest: TextSize
    all_calls: TextSize


class Outcome(NamedTuple):
    calls: int
    tokens: Tokens
    cost: float | None


class Forecast(NamedTuple):
    run: PlannedRun
    guesses: Guesses
    prices: Prices | None
    first_attempts: FirstAttempts
    one_attempt_each: Outcome
    # Missing for a suite in which nothing is repaired.
    every_attempt_used: Outcome | None


def _size_of(text: str) -> TextSize:
    return TextSize(len(text), estimated_tokens(text))


def _first_attempts(run: PlannedRun) -> FirstAttempts:
    sizes = sorted(map(_size_of, run.prompts))
    return FirstAttempts(
        shortest=sizes[0],
        # The lower of the two in the middle, so the row is about a real case.
        median=median_low(sizes),
        longest=sizes[-1],
        all_calls=TextSize(
            characters=run.meta.epochs * sum(size.characters for size in sizes),
            tokens=run.meta.epochs * sum(size.tokens for size in sizes),
        ),
    )


def _tokens_with(
    attempts: int, run: PlannedRun, prompt_tokens: int, guesses: Guesses
) -> Tokens:
    # Attempt k sends the k - 1 answers before it again, each with its feedback.
    sent_again = sum(range(attempts)) * (guesses.answer + guesses.feedback)
    return Tokens(
        input=attempts * prompt_tokens + run.conversations() * sent_again,
        output=attempts * run.conversations() * guesses.answer,
    )


def forecast(run: PlannedRun, guesses: Guesses, prices: Prices | None) -> Forecast:
    first = _first_attempts(run)

    def outcome_with(attempts: int) -> Outcome:
        tokens = _tokens_with(attempts, run, first.all_calls.tokens, guesses)
        return Outcome(
            calls=attempts * run.conversations(),
            tokens=tokens,
            cost=prices.cost_of(tokens) if prices else None,
        )

    most = run.meta.most_attempts()
    return Forecast(
        run=run,
        guesses=guesses,
        prices=prices,
        first_attempts=first,
        one_attempt_each=outcome_with(1),
        every_attempt_used=outcome_with(most) if most else None,
    )
