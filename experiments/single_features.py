"""How well one feature alone tells a violation from a lawful case.

This is how the tells of decisions 223 to 225 were found. The ranking is the one of
stumps.py, with the feature in place of a trained score. It is how often a case with a
violation has the higher number, and a tie counts as half. At 50 percent the feature
says nothing. A number below 50 gives as much away as one above it.

Two features of the wider set are shown as well. They come close to a rule. The shortest
gap is what daily rest looks at, and weekly rest is about the days off in a week.

The numbers from before those decisions cannot be measured here, because the code that
made those cases is only in the git history.

A full run takes about six seconds on six processors.
"""

from bisect import bisect_left, bisect_right
from collections.abc import Mapping, Sequence
from statistics import fmean
from typing import NamedTuple

from measurement import Block, Claim, Options, run
from stumps import (
    BY_CHANCE,
    SURFACE_FEATURES,
    WIDER_FEATURES,
    Example,
    answers_of,
    by_chance,
    examples_of,
    seed_ranges,
)

DECISIONS, METHOD = "docs/DECISIONS.md", "docs/METHOD.md"

# These stood out before decisions 223 to 225.
ONCE_A_TELL = ("shifts", "breaks: 19", "breaks: 1 to 19", "breaks: 20")
# Decision 226 leaves these.
STILL_A_TRACE = ("shifts_in_a_week: 6", "lengths: over 525", "starts: under 480")
CLOSE_TO_A_RULE = ("gaps: lowest", "shifts_in_a_week: highest")
FURTHEST = "furthest from 50% among the 95 features"
SHOWN = 5
CLAIMS: Mapping[str, Sequence[Claim]] = {
    "shifts": [
        Claim("50.6", METHOD, "number of shifts ranks a violation higher 50.6 percent"),
    ],
    "breaks: 19": [
        Claim("49.7", METHOD, "the breaks of 19 minutes 49.7 percent"),
    ],
    "shifts_in_a_week: 6": [
        Claim("51.3", DECISIONS, "it is 51.3 percent for the weeks of six shifts"),
    ],
    "lengths: over 525": [Claim("50.4", DECISIONS, "50.4 for the long shifts")],
    "starts: under 480": [Claim("50.2", DECISIONS, "50.2 for the early starts")],
}


class Ranked(NamedTuple):
    name: str
    share: float
    in_violations: float
    in_lawful_cases: float

    def distance(self) -> float:
        return abs(self.share - 0.5)

    def text(self) -> str:
        mean, lawful_mean = self.in_violations, self.in_lawful_cases
        return f"{self.share:.1%}, on average {mean:.2f} against {lawful_mean:.2f}"


def how_often_higher(violations: Sequence[float], lawful: Sequence[float]) -> float:
    ordered = sorted(lawful)
    # Adding both ends counts each lower number twice and each equal one once.
    doubled = (bisect_left(ordered, v) + bisect_right(ordered, v) for v in violations)
    return fmean(doubled) / (2 * len(ordered))


def _rank(name: str, examples: Sequence[Example]) -> Ranked:
    look = WIDER_FEATURES[name]
    violations = [look(each.surface) for each in examples if each.is_violation]
    lawful = [look(each.surface) for each in examples if not each.is_violation]
    share = how_often_higher(violations, lawful)
    return Ranked(name, share, fmean(violations), fmean(lawful))


def measure(options: Options) -> Block:
    seeds = seed_ranges(options)[0]
    examples = examples_of(seeds, options)
    surface = [_rank(name, examples) for name in SURFACE_FEATURES]
    furthest = sorted(surface, key=Ranked.distance, reverse=True)[:SHOWN]
    names = (*ONCE_A_TELL, *STILL_A_TRACE, *CLOSE_TO_A_RULE)
    shown = [_rank(name, examples) for name in names]
    return Block(
        question="How often does a violation have the higher number of the two?",
        parameters={
            "cases": len(examples),
            "seeds": f"{seeds.start} to {seeds.stop - 1}",
        },
        measured={
            BY_CHANCE: by_chance(answers_of(examples)),
            FURTHEST: ", ".join(f"{each.name} {each.share:.1%}" for each in furthest),
            **{each.name: each.text() for each in shown},
        },
    )


if __name__ == "__main__":
    run(measure, CLAIMS)
