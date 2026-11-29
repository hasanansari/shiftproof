"""Whether a program that is shown the answers finds a tell that the probes miss.

It trains boosted decision stumps on some sets and asks them about others. A stump
compares one feature with one number. AdaBoost adds up at most 50 of them, each trained
with more weight on the cases that the ones before got wrong. This is the
AdaBoostClassifier of scikit-learn with its default settings, and nothing was tuned.

The 95 surface features are the ones that decision 116 counts. The wider set adds 33 for
the gaps between the shifts of one person, the shifts in a person's week and on a day,
and the ages. No feature joins two numbers of one shift, such as its break and its
length. Two of the added ones still come close to a rule. The shortest gap is what daily
rest looks at, and a week of seven shifts has no day off.

Accuracy can hide a tell. Most cases have a violation, so the stumps agree with flag_all
on a case unless they think it is more likely lawful. The ranking shows more. It is how
often a case with a violation gets a higher score than a lawful one, which is 50 percent
if the features say nothing.

Needs scikit-learn, from the dependency group `experiments`. A full run takes about 20
seconds on six processors.
"""

import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping, Sequence
from datetime import datetime
from importlib.util import find_spec
from itertools import chain, pairwise
from math import sqrt
from operator import attrgetter
from statistics import fmean
from typing import NamedTuple
from zoneinfo import ZoneInfo

from measurement import Block, Claim, Options, for_each, run, share_of, with_interval

from shiftproof.cases.build import build_cases
from shiftproof.model import Rota, Shift
from shiftproof.scoring.stats import Z_95, Bounds
from shiftproof.workers import age_on

DECISIONS, METHOD = "docs/DECISIONS.md", "docs/METHOD.md"


class Surface(NamedTuple):
    """The numbers that can be read off a rota, sorted. Times of day are in minutes."""

    lengths: Sequence[int]
    breaks: Sequence[int]
    starts: Sequence[int]
    ends: Sequence[int]
    shifts_in_a_week: Sequence[int]
    shifts_on_a_day: Sequence[int]
    gaps: Sequence[int]
    ages: Sequence[int]


Feature = Callable[[Surface], float]


def _minutes(start: datetime, end: datetime) -> int:
    return round((end - start).total_seconds() / 60)


def _gaps(shifts: Iterable[Shift]) -> list[int]:
    by_person: defaultdict[str, list[Shift]] = defaultdict(list)
    for shift in sorted(shifts, key=attrgetter("start")):
        by_person[shift.employee_id].append(shift)
    return [
        _minutes(before.end, after.start)
        for own in by_person.values()
        for before, after in pairwise(own)
    ]


def surface_of(rota: Rota) -> Surface:
    zone, shifts = ZoneInfo(rota.timezone), rota.shifts
    starts = [shift.start.astimezone(zone) for shift in shifts]
    ends = [shift.end.astimezone(zone) for shift in shifts]
    days = [rota.business_date(shift) for shift in shifts]
    weeks = [
        (shift.employee_id, day.isocalendar()[:2])
        for shift, day in zip(shifts, days, strict=True)
    ]
    ages = [age_on(each.date_of_birth, min(days)) for each in rota.employees]
    return Surface(
        lengths=sorted(_minutes(shift.start, shift.end) for shift in shifts),
        breaks=sorted(shift.unpaid_break_minutes for shift in shifts),
        starts=sorted(60 * start.hour + start.minute for start in starts),
        ends=sorted(60 * end.hour + end.minute for end in ends),
        shifts_in_a_week=sorted(Counter(weeks).values()),
        shifts_on_a_day=sorted(Counter(days).values()),
        gaps=sorted(_gaps(shifts)),
        ages=sorted(ages),
    )


def _ranks(name: str) -> dict[str, Feature]:
    values = attrgetter(name)
    return {
        f"{name}: mean": lambda s: fmean(values(s)),
        f"{name}: lowest": lambda s: values(s)[0],
        f"{name}: 2nd lowest": lambda s: values(s)[1],
        f"{name}: 4th lowest": lambda s: values(s)[3],
        f"{name}: lower quartile": lambda s: values(s)[len(values(s)) // 4],
        f"{name}: median": lambda s: values(s)[len(values(s)) // 2],
        f"{name}: upper quartile": lambda s: values(s)[3 * len(values(s)) // 4],
        f"{name}: 4th highest": lambda s: values(s)[-4],
        f"{name}: 2nd highest": lambda s: values(s)[-2],
        f"{name}: highest": lambda s: values(s)[-1],
    }


def _between(name: str, low: float, high: float) -> Feature:
    values = attrgetter(name)
    return lambda s: sum(low <= value <= high for value in values(s))


def _equal(name: str, *wanted: int) -> dict[str, Feature]:
    return {f"{name}: {n}": _between(name, n, n) for n in wanted}


def _within(name: str, *ranges: tuple[int, int]) -> dict[str, Feature]:
    return {f"{name}: {a} to {b}": _between(name, a, b) for a, b in ranges}


def _above(name: str, *limits: int) -> dict[str, Feature]:
    return {f"{name}: over {n}": _between(name, n + 1, float("inf")) for n in limits}


def _below(name: str, *limits: int) -> dict[str, Feature]:
    return {f"{name}: under {n}": _between(name, 0, n - 1) for n in limits}


def _on_the_minute(name: str, minute: int) -> Feature:
    values = attrgetter(name)
    return lambda s: sum(value % 60 == minute for value in values(s))


SURFACE_FEATURES: Mapping[str, Feature] = {
    "shifts": lambda s: len(s.starts),
    **_equal("shifts_in_a_week", 4, 6),
    **_ranks("lengths"),
    **_ranks("breaks"),
    **_ranks("starts"),
    **_ranks("ends"),
    **_equal("breaks", 0, 5, 10, 15, 19, 20, 21, 29, 30, 31),
    "breaks: 19 or 29": lambda s: sum(value in (19, 29) for value in s.breaks),
    **_within("breaks", (1, 19), (1, 10), (11, 19), (21, 29)),
    **_above("lengths", 480, 495, 510, 525, 540, 555, 570, 585, 600, 610),
    **_equal("starts", 360),
    **_below("starts", 365, 370, 390, 420, 450, 480, 510, 540),
    **_below("ends", 550, 570, 600, 630, 660, 690, 720, 780),
    **_above("ends", 1230, 1260, 1275, 1290, 1305, 1315),
    "starts: on the hour": _on_the_minute("starts", 0),
    "starts: on the half hour": _on_the_minute("starts", 30),
    "ends: on the hour": _on_the_minute("ends", 0),
    "ends: on the half hour": _on_the_minute("ends", 30),
}
WIDER_FEATURES: Mapping[str, Feature] = {
    **SURFACE_FEATURES,
    **_ranks("gaps"),
    **_ranks("shifts_in_a_week"),
    **_ranks("shifts_on_a_day"),
    **_equal("ages", 16, 17),
    **_above("ages", 17),
}

FEATURE_SETS = {len(each): each for each in (SURFACE_FEATURES, WIDER_FEATURES)}
SURFACE, WIDER = FEATURE_SETS

FLAG_ALL = "right verdicts of flag_all"
RIGHT = "right verdicts with {} features"
RANKED = "violation ranked above a lawful case with {} features"
LAWFUL = "cases called lawful with {} features"
HEAVIEST = "heaviest of {} features"
BY_CHANCE = "violation ranked above a lawful case by chance"
CLAIMS: Mapping[str, Sequence[Claim]] = {
    RIGHT.format(SURFACE): [
        Claim("63.6", DECISIONS, "they got 63.6 percent of the verdicts right"),
        Claim("63.6", METHOD, "they got 63.6 percent of the verdicts right"),
    ],
    RANKED.format(SURFACE): [
        Claim("57 to 59", DECISIONS, "It is 57 to 59 percent on the 95 features"),
        Claim("57 to 59", METHOD, "With the 95 features it is 57 to 59 percent"),
    ],
    RIGHT.format(WIDER): [
        Claim("63.6", DECISIONS, "the accuracy is still 63.6"),
        Claim("63.6", METHOD, "no more than 63.6 percent of the verdicts right"),
    ],
    RANKED.format(WIDER): [
        Claim("70", DECISIONS, "weekly and daily counts and ages it is 70 percent"),
        Claim("70", METHOD, "The ranking went up to 70 percent"),
    ],
}

SEEDS, COPIES = 300, 3
QUICK_SEEDS, QUICK_COPIES = 2, 1
TRAININGS = 3
FEATURES_SHOWN = 6


class Job(NamedTuple):
    seed: int
    copies: int


class Example(NamedTuple):
    is_violation: bool
    surface: Surface


class Training(NamedTuple):
    feature_set: int
    train: Sequence[Example]
    test: Sequence[Example]
    seed: int


class Result(NamedTuple):
    right: int
    called_lawful: int
    ranked: float
    weights: Mapping[str, float]


def _examples(job: Job) -> list[Example]:
    cases = build_cases(job.seed, job.copies)
    return [Example(bool(case.answer), surface_of(case.rota)) for case in cases]


def answers_of(examples: Sequence[Example]) -> list[bool]:
    return [example.is_violation for example in examples]


def _train(training: Training) -> Result:
    # Imported late, so that a test can read the claims without scikit-learn.
    from sklearn.ensemble import AdaBoostClassifier
    from sklearn.metrics import roc_auc_score

    features = FEATURE_SETS[training.feature_set]

    def rows(examples: Sequence[Example]) -> list[list[float]]:
        return [[look(each.surface) for look in features.values()] for each in examples]

    stumps = AdaBoostClassifier(random_state=training.seed)
    stumps.fit(rows(training.train), answers_of(training.train))
    unseen, answers = rows(training.test), answers_of(training.test)
    verdicts = [bool(verdict) for verdict in stumps.predict(unseen)]
    return Result(
        right=sum(a == b for a, b in zip(verdicts, answers, strict=True)),
        called_lawful=verdicts.count(False),
        ranked=float(roc_auc_score(answers, stumps.decision_function(unseen))),
        weights=dict(zip(features, stumps.feature_importances_, strict=True)),
    )


def _heaviest(results: Sequence[Result]) -> str:
    means = {
        name: fmean(result.weights[name] for result in results)
        for name in results[0].weights
    }
    used = sorted(filter(means.get, means), key=means.__getitem__, reverse=True)
    return ", ".join(f"{name} ({means[name]:.0%})" for name in used[:FEATURES_SHOWN])


def _rows(results: Sequence[Result], cases: int) -> dict[str, str]:
    return {
        RIGHT: ", ".join(share_of(result.right, cases) for result in results),
        LAWFUL: ", ".join(f"{result.called_lawful / cases:.1%}" for result in results),
        RANKED: ", ".join(f"{result.ranked:.1%}" for result in results),
        HEAVIEST: _heaviest(results),
    }


def by_chance(answers: Sequence[bool]) -> str:
    """What the Mann-Whitney statistic does if the scores say nothing."""
    violations, lawful = answers.count(True), answers.count(False)
    margin = Z_95 * sqrt((len(answers) + 1) / (12 * violations * lawful))
    return with_interval(0.5, Bounds(0.5 - margin, 0.5 + margin))


def seed_ranges(options: Options) -> list[range]:
    """The seeds to test on, and then those of every training."""
    size = QUICK_SEEDS if options.quick else SEEDS
    starts = [options.seed + size * number for number in range(TRAININGS + 1)]
    ranges = [range(start, start + size) for start in starts]
    assert len(set(chain(*ranges))) == sum(map(len, ranges)), "a seed is used twice"
    return ranges


def examples_of(seeds: range, options: Options) -> list[Example]:
    copies = QUICK_COPIES if options.quick else COPIES
    jobs = [Job(seed, copies) for seed in seeds]
    return list(chain(*for_each(jobs, _examples, options)))


def measure(options: Options) -> Block:
    ranges = seed_ranges(options)
    test, *trains = [examples_of(seeds, options) for seeds in ranges]
    trainings = [
        Training(feature_set, train, test, seeds.start)
        for feature_set in FEATURE_SETS
        for seeds, train in zip(ranges[1:], trains, strict=True)
    ]
    results = for_each(trainings, _train, options)
    answers = answers_of(test)
    measured = {
        FLAG_ALL: share_of(answers.count(True), len(test)),
        BY_CHANCE: by_chance(answers),
    }
    for number, feature_set in enumerate(FEATURE_SETS):
        own = results[number * TRAININGS : (number + 1) * TRAININGS]
        rows = _rows(own, len(test))
        measured |= {row.format(feature_set): text for row, text in rows.items()}
    return Block(
        question="Do boosted stumps learn from examples what the probes do not see?",
        parameters={
            "cases to train on": f"{len(trains[0])}, three times",
            "their seeds": ", ".join(f"{r.start} to {r.stop - 1}" for r in ranges[1:]),
            "other cases to test on": len(test),
            "test seeds": f"{ranges[0].start} to {ranges[0].stop - 1}",
        },
        measured=measured,
    )


if __name__ == "__main__":
    if find_spec("sklearn") is None:
        sys.exit("scikit-learn is missing. Start this with uv run --group experiments")
    run(measure, CLAIMS)
