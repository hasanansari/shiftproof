"""What the scripts here share: two options, and the block that each of them prints."""

import argparse
import os
from collections.abc import Callable, Iterable, Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev
from typing import NamedTuple, TypeVar

from shiftproof.scoring.stats import Z_95, Bounds, wilson_interval

ROOT = Path(__file__).parents[1]

JobT = TypeVar("JobT")
ResultT = TypeVar("ResultT")


class Options(NamedTuple):
    seed: int = 0
    quick: bool = False


class Claim(NamedTuple):
    """A number that a document gives, and the words around it that find its line."""

    number: str
    document: str
    words: str

    def lines(self) -> list[int]:
        text = (ROOT / self.document).read_text(encoding="utf-8")
        lines = enumerate(text.splitlines(), start=1)
        return [number for number, line in lines if self.words in line]


# What a script measures, and the documents that give a number for it.
Claims = Mapping[str, Sequence[Claim]]


class Block(NamedTuple):
    question: str
    parameters: Mapping[str, object]
    measured: Mapping[str, str]


def _with_interval(share: float, bounds: Bounds, unit: str = "%") -> str:
    low, high = bounds
    return f"{100 * share:.1f}{unit} ({100 * low:.1f} to {100 * high:.1f})"


def share_of(count: int, total: int) -> str:
    return _with_interval(count / total, wilson_interval(count / total, total))


def _bounds_of_mean(values: Sequence[float]) -> Bounds:
    mean, margin = fmean(values), Z_95 * stdev(values) / sqrt(len(values))
    return Bounds(mean - margin, mean + margin)


def mean_of(shares: Sequence[float]) -> str:
    return _with_interval(fmean(shares), _bounds_of_mean(shares))


def points_of(differences: Sequence[float]) -> str:
    return _with_interval(fmean(differences), _bounds_of_mean(differences), " points")


def for_each(
    jobs: Iterable[JobT], work: Callable[[JobT], ResultT], options: Options
) -> list[ResultT]:
    """A quick run is over before other processes would have started."""
    if options.quick:
        return list(map(work, jobs))
    # Half of the processors, so that the computer stays usable.
    with ProcessPoolExecutor((os.cpu_count() or 2) // 2) as pool:
        return list(pool.map(work, jobs))


def _claim_line(claim: Claim) -> str:
    lines = ", ".join(map(str, claim.lines())) or "not found"
    return f"    claimed: {claim.number} in {claim.document}, line {lines}"


def render(block: Block, claims: Claims, options: Options) -> str:
    warning = ["quick run, too small to say anything about a claim"]
    lines = [
        *(warning if options.quick else []),
        block.question,
        *(f"  {name}: {value}" for name, value in block.parameters.items()),
        "  in brackets: 95% intervals",
        "",
    ]
    for name, number in block.measured.items():
        lines += [f"{name}: {number}", *map(_claim_line, claims.get(name, ()))]
    return "\n".join(lines)


def run(
    measure: Callable[[Options], Block],
    claims: Claims,
    arguments: Sequence[str] | None = None,
) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=Options().seed)
    parser.add_argument("--quick", action="store_true", help="only to try the script")
    given = parser.parse_args(arguments)
    options = Options(given.seed, given.quick)
    print(render(measure(options), claims, options))
