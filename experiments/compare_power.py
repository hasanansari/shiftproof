"""How often `compare` notices that one model is worse than another.

Model A passes 70 percent of the cases and model B fewer, each asked once. A drop is
noticed if compare_paired, which the command uses, says that A is better.

The two models fail independently of each other, except in one row. There the hard cases
are the same for both. A model passes 95 percent of the easy cases and 5 percent of the
hard ones. Its pass rate gives the share of easy cases, and every case that is easy for
B is easy for A.

The last rows are exact and come from no simulation. They count the cases that only one
side passed, where the other side passed none alone. Cases that both passed or both
failed are not counted. The interval of `compare` holds 0 if more than 2.5 percent of
all draws miss every one of them.

A full run takes about five minutes on six processors, because every comparison draws
its cases 10,000 times.
"""

from collections import Counter
from fractions import Fraction
from itertools import count, product
from random import Random
from typing import NamedTuple

from measurement import Block, Claim, Options, for_each, run, share_of

from shiftproof.scoring.paired import PassCounts, Verdict, compare_paired


class Setting(NamedTuple):
    cases: int
    a_passes: float
    b_passes: float
    same_hard_cases: bool = False

    def name(self) -> str:
        drop = f"a drop from {self.a_passes:.0%} to {self.b_passes:.0%}"
        hard = " with the same hard cases" if self.same_hard_cases else ""
        return f"{drop} on {self.cases} cases{hard} is noticed"


SIZES = (12, 33, 110)
DROPS = [Setting(cases, 0.7, b) for b in (0.6, 0.5, 0.4, 0.3) for cases in SIZES]
SAME_HARD_CASES = Setting(33, 0.7, 0.5, same_hard_cases=True)
NO_DROPS = [Setting(cases, rate, rate) for rate in (0.5, 0.7, 0.9) for cases in SIZES]
LEAST_WRONG = "one of two equal models is called better, at the least"
MOST_WRONG = "one of two equal models is called better, at the most"
ENOUGH_TO_COMPARE = "cases that only one side passed, enough for compare"
ENOUGH_TO_SIGN = "cases that only one side passed, enough for a sign test"

DESIGN, METHOD, README = "docs/DESIGN.md", "docs/METHOD.md", "README.md"
DECISIONS = "docs/DECISIONS.md"
# The table in DESIGN.md, a row for each pass rate of B.
TABLE = {
    "| 60% | 7% | 12% | 33% |": ("7%", "12%", "33%"),
    "| 50% | 16% | 36% | 83% |": ("16%", "36%", "83%"),
    "| 40% | 32% | 66% | 100% |": ("32%", "66%", "100%"),
    "| 30% | 51% | 89% | 100% |": ("51%", "89%", "100%"),
}
IN_THE_TABLE = [
    Claim(number, DESIGN, row) for row, numbers in TABLE.items() for number in numbers
]
ELSEWHERE = {
    Setting(12, 0.7, 0.5): [Claim("16%", METHOD, "16 percent of the time with 12")],
    Setting(33, 0.7, 0.5): [
        Claim("36%", METHOD, "36 percent with 33"),
        Claim("one time in three", README, "about one time in three"),
    ],
    Setting(110, 0.7, 0.5): [
        Claim("83%", METHOD, "83 percent with 110"),
        Claim("four times in five", README, "about four times in five"),
    ],
}
CLAIMS = {
    **{
        drop.name(): [claim, *ELSEWHERE.get(drop, [])]
        for drop, claim in zip(DROPS, IN_THE_TABLE, strict=True)
    },
    SAME_HARD_CASES.name(): [Claim("62%", DESIGN, "noticed 62 percent of the time")],
    LEAST_WRONG: [Claim("2%", DESIGN, "better in 2 to 7 percent")],
    MOST_WRONG: [Claim("7%", DESIGN, "better in 2 to 7 percent")],
    ENOUGH_TO_COMPARE: [
        Claim("four", DECISIONS, "Four cases that only B passed are enough"),
        Claim("four", METHOD, "Four cases that only one side passed are enough"),
    ],
    ENOUGH_TO_SIGN: [
        Claim("six", DECISIONS, "sign test at the same level asks for six"),
        Claim("six", METHOD, "sign test at the same level would ask for six"),
    ],
}

EASY, HARD = 0.95, 0.05
# What a 95 percent interval leaves out at each end.
TAIL = Fraction(25, 1000)
TRIALS, TRIALS_IN_A_JOB = 2_000, 50
QUICK_TRIALS = 1


class Job(NamedTuple):
    setting: Setting
    seed: str
    trials: int


def _chance(setting: Setting, rate: float, difficulty: float) -> float:
    if not setting.same_hard_cases:
        return rate
    return EASY if difficulty < (rate - HARD) / (EASY - HARD) else HARD


def _verdict(setting: Setting, random: Random) -> Verdict:
    difficulties = [random.random() for _ in range(setting.cases)]
    a, b = (
        [int(random.random() < _chance(setting, rate, each)) for each in difficulties]
        for rate in (setting.a_passes, setting.b_passes)
    )
    return compare_paired(PassCounts(a, 1), PassCounts(b, 1)).verdict()


def _verdicts(job: Job) -> Counter[Verdict]:
    random = Random(job.seed)
    return Counter(_verdict(job.setting, random) for _ in range(job.trials))


def _jobs(settings: list[Setting], options: Options) -> list[Job]:
    trials = QUICK_TRIALS if options.quick else TRIALS_IN_A_JOB
    parts = range(1 if options.quick else TRIALS // TRIALS_IN_A_JOB)
    return [
        Job(setting, f"{options.seed} {setting} {part}", trials)
        for setting, part in product(settings, parts)
    ]


def _simulate(options: Options) -> dict[Setting, Counter[Verdict]]:
    verdicts = {each: Counter[Verdict]() for each in (*DROPS, SAME_HARD_CASES)}
    verdicts |= {each: Counter[Verdict]() for each in NO_DROPS}
    jobs = _jobs(list(verdicts), options)
    for job, found in zip(jobs, for_each(jobs, _verdicts, options), strict=True):
        verdicts[job.setting] += found
    return verdicts


def _chance_to_miss(decided: int, cases: int) -> Fraction:
    """How many of all draws of this many cases have none of the decided ones."""
    return Fraction(cases - decided, cases) ** cases


def _enough_to_compare(cases: int) -> int:
    return next(n for n in count(1) if _chance_to_miss(n, cases) <= TAIL)


def _enough_to_sign() -> int:
    """All n cases go one way with a chance of 1 in 2^n, and the test has two sides."""
    return next(n for n in count(1) if 2 * Fraction(1, 2**n) <= 2 * TAIL)


def measure(options: Options) -> Block:
    verdicts = _simulate(options)
    trials = verdicts[SAME_HARD_CASES].total()
    noticed = {
        each.name(): share_of(verdicts[each][Verdict.A_IS_BETTER], trials)
        for each in (*DROPS, SAME_HARD_CASES)
    }
    unclear = [verdicts[each][Verdict.NO_CLEAR_DIFFERENCE] for each in NO_DROPS]
    enough = (f"{_enough_to_compare(cases)} of {cases}" for cases in SIZES)
    return Block(
        question="How large does a drop have to be before compare notices it?",
        parameters={
            "seed": options.seed,
            "simulated comparisons in each row": f"{trials:,}",
            "equal models": "both pass 50%, 70% or 90% of 12, 33 or 110 cases",
        },
        measured={
            **noticed,
            LEAST_WRONG: share_of(trials - max(unclear), trials),
            MOST_WRONG: share_of(trials - min(unclear), trials),
            ENOUGH_TO_COMPARE: f"{', '.join(enough)}, exact",
            ENOUGH_TO_SIGN: f"{_enough_to_sign()}, exact",
        },
    )


if __name__ == "__main__":
    run(measure, CLAIMS)
