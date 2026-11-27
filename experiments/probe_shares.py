"""Whether a probe flags cases with a violation more often than lawful ones.

A probe that finds nothing flags both kinds equally often. The sets are the ones that
tests/test_probes.py builds. The interval of a difference comes from its spread between
the sets.

A lawful case is any case with an empty key. Either nothing touched its rota, or a
change to it still kept the limit.

A full run takes about two seconds.
"""

from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from statistics import fmean
from typing import NamedTuple

from measurement import Block, Claim, Options, for_each, mean_of, points_of, run
from probe_means import COPIES, scores_by_method

from shiftproof.cases.build import Case, build_cases
from shiftproof.cases.mutations import Expectation, Family
from shiftproof.cases.targets import Margin
from shiftproof.model import Rota
from shiftproof.scoring.probes import probes
from shiftproof.scoring.summary import Scores, Verdicts
from shiftproof.workers import age_on

DECISIONS, METHOD = "docs/DECISIONS.md", "docs/METHOD.md"
BREAK_LEFT = "break that a just_under case leaves an adult"
LAWFUL_WITH_ODD_BREAKS = "lawful cases with a break of 19 minutes"
CLAIMS: Mapping[str, Sequence[Claim]] = {
    "odd_breaks": [
        Claim("7", DECISIONS, "the largest difference is 7 points, for `odd_breaks`"),
        Claim("7", METHOD, "the largest difference was 7 points, for `odd_breaks`"),
    ],
    BREAK_LEFT: [
        Claim("19", DECISIONS, "case leaves an adult a break of 19 minutes"),
    ],
    LAWFUL_WITH_ODD_BREAKS: [
        Claim("41%", DECISIONS, "41 percent of the clean cases have such a break too"),
    ],
}

SEEDS, QUICK_SEEDS = 40, 2
ADULT = 18


class MeasuredSet(NamedTuple):
    scores: Mapping[str, Scores]
    breaks_left: Sequence[int]


def _breaks_of_adults(rota: Rota, found: Expectation) -> Iterator[int]:
    born = {each.id: each.date_of_birth for each in rota.employees}
    if age_on(born[found.employee_id], found.business_date) < ADULT:
        return
    for shift in rota.shifts:
        place = (shift.employee_id, rota.business_date(shift))
        if place == (found.employee_id, found.business_date):
            yield shift.unpaid_break_minutes


def _breaks_left_to_adults(cases: Sequence[Case]) -> list[int]:
    return [
        minutes
        for case in cases
        if (case.family, case.margin) == (Family.BREAKS, Margin.JUST_UNDER)
        for found in case.answer
        for minutes in _breaks_of_adults(case.rota, found)
    ]


def _measure_set(seed: int) -> MeasuredSet:
    cases = build_cases(seed, COPIES)
    return MeasuredSet(scores_by_method(cases), _breaks_left_to_adults(cases))


def _violations_flagged(verdicts: Verdicts) -> float:
    caught = verdicts.true_positives
    return caught / (caught + verdicts.false_negatives)


def _lawful_flagged(verdicts: Verdicts) -> float:
    wrong = verdicts.false_positives
    return wrong / (wrong + verdicts.true_negatives)


def _shares(sets: Sequence[MeasuredSet], probe: str) -> str:
    verdicts = [each.scores[probe].verdicts for each in sets]
    violations = list(map(_violations_flagged, verdicts))
    lawful = list(map(_lawful_flagged, verdicts))
    differences = [a - b for a, b in zip(violations, lawful, strict=True)]
    shares = f"{fmean(violations):.1%} of violations and {fmean(lawful):.1%} of lawful"
    return f"{points_of(differences)}, {shares} cases"


def _listed(breaks: Sequence[int]) -> str:
    counts = Counter(breaks).most_common()
    return ", ".join(f"{minutes} minutes in {n} cases" for minutes, n in counts)


def measure(options: Options) -> Block:
    first, count = options.seed, QUICK_SEEDS if options.quick else SEEDS
    sets = for_each(range(first, first + count), _measure_set, options)
    with_odd_breaks = [
        _lawful_flagged(each.scores["odd_breaks"].verdicts) for each in sets
    ]
    return Block(
        question="Does a probe flag violations more often than lawful cases?",
        parameters={"sets": f"seeds {first} to {first + count - 1}, copies {COPIES}"},
        measured={
            **{probe.name: _shares(sets, probe.name) for probe in probes()},
            BREAK_LEFT: _listed([left for each in sets for left in each.breaks_left]),
            LAWFUL_WITH_ODD_BREAKS: mean_of(with_odd_breaks),
        },
    )


if __name__ == "__main__":
    run(measure, CLAIMS)
