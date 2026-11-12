"""What a passing case took, in tokens and at prices that the reader gives."""

from collections.abc import Sequence

from pydantic import NonNegativeFloat

from shiftproof.model import FrozenModel
from shiftproof.scoring.answers import Tokens

TOKENS_PRICED_TOGETHER = 1_000_000


class Prices(FrozenModel):
    """Per million tokens, in whatever currency the reader thinks in."""

    input: NonNegativeFloat
    output: NonNegativeFloat

    def cost_of(self, tokens: Tokens) -> float:
        total = tokens.input * self.input + tokens.output * self.output
        return total / TOKENS_PRICED_TOGETHER


class Cost(FrozenModel):
    amount: float
    prices: Prices


class PassingCase(FrozenModel):
    """An equal share of all the tokens, those of the failed cases included."""

    input: float
    output: float
    cost: Cost | None


class Usage(FrozenModel):
    runs: tuple[Tokens, ...]
    passing_case: PassingCase | None


def _share_of(total: Tokens, passes: int, prices: Prices | None) -> PassingCase:
    return PassingCase(
        input=total.input / passes,
        output=total.output / passes,
        cost=(
            Cost(amount=prices.cost_of(total) / passes, prices=prices)
            if prices
            else None
        ),
    )


def usage_of(runs: Sequence[Tokens], passes: int, prices: Prices | None) -> Usage:
    total = Tokens(
        input=sum(run.input for run in runs), output=sum(run.output for run in runs)
    )
    return Usage(
        runs=tuple(runs),
        passing_case=_share_of(total, passes, prices) if passes else None,
    )
