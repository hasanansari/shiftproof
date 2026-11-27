"""What naming a colleague at random gets in Suite B, always with an hour's break.

Every colleague is named once in every case, and the scorer of `cover score` says who
passes. The chance of a random name follows from that without drawing one.

With three answers there are two ways to guess. One names three different colleagues, as
a guesser would who only hears that a name was wrong. The other draws each name anew and
takes nothing from the feedback, so it can repeat one. It passes if one of three
independent answers does. No case is refused, so one that nobody can cover never passes.

A full run takes about five seconds.
"""

from collections.abc import Sequence
from math import comb
from typing import NamedTuple

from measurement import Block, Claim, Options, for_each, mean_of, run

from shiftproof.cover.answers import Cover, CoverPredictions, Decision
from shiftproof.cover.build import build_covers
from shiftproof.cover.summary import scored_covers

DESIGN, METHOD = "docs/DESIGN.md", "docs/METHOD.md"
ONE = "passes with one answer"
THREE_DIFFERENT = "passes with three answers and another name each time"
THREE_INDEPENDENT = "passes with three independent answers"
CLAIMS = {
    ONE: [
        Claim("27%", DESIGN, "it would pass 27 percent with one answer"),
        Claim("27%", METHOD, "would pass 27 percent of the cases of Suite B"),
    ],
    THREE_DIFFERENT: [
        Claim("55%", DESIGN, "another name each time it would pass 55 percent"),
        Claim("55%", METHOD, "and 55 percent with three different names"),
    ],
    THREE_INDEPENDENT: [
        Claim("50%", DESIGN, "may repeat one, that is 50 percent"),
    ],
}

ANSWERS = 3
BREAK = 60
SEEDS, COPIES = 40, 3
QUICK_SEEDS, QUICK_COPIES = 2, 1


class Job(NamedTuple):
    seed: int
    copies: int


class Chances(NamedTuple):
    """The chance to pass a case, as the mean of the cases of one set."""

    one: float
    three_different: float
    three_independent: float


def _chances(lawful: int, colleagues: int) -> Chances:
    unlawful = colleagues - lawful
    return Chances(
        one=lawful / colleagues,
        three_different=1 - comb(unlawful, ANSWERS) / comb(colleagues, ANSWERS),
        three_independent=1 - (unlawful / colleagues) ** ANSWERS,
    )


def _mean_chances(job: Job) -> Chances:
    cases = build_covers(job.seed, job.copies)
    names = [case.situation.colleagues() for case in cases]
    # Run n names colleague n of every case. All cases have as many.
    runs = [
        {
            case.key.id: Decision(
                cover=Cover(employee_id=name, unpaid_break_minutes=BREAK)
            )
            for case, name in zip(cases, names_of_run, strict=True)
        }
        for names_of_run in zip(*names, strict=True)
    ]
    scored = scored_covers([case.key for case in cases], CoverPredictions(tuple(runs)))
    by_case = zip(*scored, strict=True)
    chances = [_chances(sum(s.passes() for s in each), len(runs)) for each in by_case]
    return Chances(*(sum(each) / len(cases) for each in zip(*chances, strict=True)))


def measure(options: Options) -> Block:
    seeds, copies = (QUICK_SEEDS, QUICK_COPIES) if options.quick else (SEEDS, COPIES)
    jobs = [Job(options.seed + number, copies) for number in range(seeds)]
    sets: Sequence[Chances] = for_each(jobs, _mean_chances, options)
    return Block(
        question="How far does a random name get in Suite B?",
        parameters={
            "sets": f"seeds {jobs[0].seed} to {jobs[-1].seed}, copies {copies}",
            "cases": len(jobs) * copies * 4,
            "unpaid break": f"{BREAK} minutes",
        },
        measured={
            ONE: mean_of([each.one for each in sets]),
            THREE_DIFFERENT: mean_of([each.three_different for each in sets]),
            THREE_INDEPENDENT: mean_of([each.three_independent for each in sets]),
        },
    )


if __name__ == "__main__":
    run(measure, CLAIMS)
