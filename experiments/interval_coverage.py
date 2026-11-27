"""How often an interval over attempts and one over cases hold the true rate.

An agent has a true rate of 70 percent, and in each of its five runs it gives the same
answers to 33 cases. Every agent gets a new set of cases. The intervals come from
wilson_interval, which the reports use.

A full run takes less than a second.
"""

from collections import Counter
from random import Random

from measurement import Block, Claim, Options, error_of_share, percent, run

from shiftproof.scoring.stats import wilson_interval

OVER_ATTEMPTS = "an interval over the 165 attempts holds the true rate"
OVER_CASES = "an interval over the 33 cases holds the true rate"
CLAIMS = {
    OVER_ATTEMPTS: [
        Claim("65%", "docs/DECISIONS.md", "held the true rate 65 percent of the time"),
        Claim("65%", "docs/METHOD.md", "held the true rate 65 percent of the time"),
    ],
    OVER_CASES: [
        Claim("97%", "docs/DECISIONS.md", "one on the 33 cases 97 percent"),
        Claim("97%", "docs/METHOD.md", "one over the 33 cases 97 percent"),
    ],
}

TRUE_RATE = 0.7
CASES = 33
RUNS = 5
AGENTS = 100_000
QUICK_AGENTS = 500


def _holds_the_rate(passed: int, n: int) -> bool:
    low, high = wilson_interval(passed / CASES, n)
    return low <= TRUE_RATE <= high


def _share_that_holds(agents: Counter[int], n: int) -> str:
    holding = sum(agents[passed] for passed in agents if _holds_the_rate(passed, n))
    share = holding / agents.total()
    return percent(share, error_of_share(share, agents.total()))


def measure(options: Options) -> Block:
    random = Random(options.seed)
    agents = Counter(
        sum(random.random() < TRUE_RATE for _ in range(CASES))
        for _ in range(QUICK_AGENTS if options.quick else AGENTS)
    )
    return Block(
        question="If five runs give the same answers, which interval is honest?",
        parameters={
            "seed": options.seed,
            "simulated agents": f"{agents.total():,}",
            "true rate": f"{TRUE_RATE:.0%}",
            "cases": CASES,
            "runs": RUNS,
        },
        measured={
            OVER_ATTEMPTS: _share_that_holds(agents, CASES * RUNS),
            OVER_CASES: _share_that_holds(agents, CASES),
        },
    )


if __name__ == "__main__":
    run(measure, CLAIMS)
