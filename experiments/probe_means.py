"""How many verdicts a probe gets right on average, and the baselines next to it.

A verdict says whether a rota has a violation at all. Every method answers the same sets
of 33 cases. The interval comes from the spread between the sets.

The "before" column in both documents belongs to the cases as they were before clean
rotas got irregular times. This script cannot measure it, because that generator is only
in the git history.

A full run takes about two seconds.
"""

from collections.abc import Mapping, Sequence

from measurement import Block, Claim, Options, for_each, mean_of, run

from shiftproof.cases.build import Case, build_cases
from shiftproof.scoring.compare import compare_methods
from shiftproof.scoring.summary import Scores

DESIGN, METHOD = "docs/DESIGN.md", "docs/METHOD.md"


def _in_both(number: str, row: str) -> list[Claim]:
    return [Claim(number, DESIGN, row), Claim(number, METHOD, row)]


CLAIMS: Mapping[str, Sequence[Claim]] = {
    "null": [Claim("36.4%", DESIGN, "| `null` | 36.4% | 36.4% |")],
    "flag_all": _in_both("63.6%", "| `flag_all` | 63.6% | 63.6% |"),
    "random": [Claim("49.1%", DESIGN, "| `random` | 49.1% | 49.1% |")],
    "odd_details": _in_both("63.6%", "| `odd_details` | 97.8% | 63.6% |"),
    "long_shifts": _in_both("51.9%", "| `long_shifts` | | 51.9% |"),
    "odd_breaks": _in_both("51.9%", "| `odd_breaks` | | 51.9% |"),
    "late_ends": _in_both("42.1%", "| `late_ends` | | 42.1% |"),
    "many_shifts": _in_both("51.3%", "| `many_shifts` | | 51.3% |"),
    "one_rule": _in_both("61.6%", "| `one_rule` | | 61.6% |"),
    "seven_days": _in_both("45.5%", "| `seven_days` | | 45.5% |"),
}

COPIES = 3
SEEDS, QUICK_SEEDS = 50, 2


def scores_by_method(cases: Sequence[Case]) -> dict[str, Scores]:
    methods = compare_methods(cases, [case.rota for case in cases]).methods
    return {method.name: method.scores for method in methods}


def _scores_on_set(seed: int) -> dict[str, Scores]:
    return scores_by_method(build_cases(seed, COPIES))


def measure(options: Options) -> Block:
    first, count = options.seed, QUICK_SEEDS if options.quick else SEEDS
    sets = for_each(range(first, first + count), _scores_on_set, options)
    return Block(
        question="What share of its verdicts does a method get right?",
        parameters={"sets": f"seeds {first} to {first + count - 1}, copies {COPIES}"},
        measured={
            name: mean_of([scores[name].verdict.rate for scores in sets])
            for name in sets[0]
        },
    )


if __name__ == "__main__":
    run(measure, CLAIMS)
