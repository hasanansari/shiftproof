from collections.abc import Sequence
from datetime import date
from statistics import fmean
from typing import NamedTuple

import pytest

from shiftproof.cases.build import build_cases
from shiftproof.model import Rota, Shift
from shiftproof.rules.registry import registered_rule_ids
from shiftproof.scoring.answers import Claim
from shiftproof.scoring.compare import compare_methods
from shiftproof.scoring.probes import probes
from shiftproof.scoring.summary import Scores
from tests.builders import Span, worked, worker

PROBES = {probe.name: probe for probe in probes()}
MONDAY = date(2026, 11, 2)

ORDINARY = ("09:07", "15:12")


def ask(name: str, shifts: Sequence[Shift]) -> list[Claim]:
    rota = Rota(id="r1", employees=(worker(),), shifts=tuple(shifts))
    return list(PROBES[name].answer(rota))


def days_flagged_for_every_rule(name: str, shifts: Sequence[Shift]) -> list[int]:
    claims = ask(name, shifts)
    days = sorted({claim.business_date.day for claim in claims})
    assert len(claims) == len(days) * len(registered_rule_ids())
    return days


def spread(span: Span, count: int, unpaid: int = 30) -> list[Shift]:
    """The same hours on each day of November and then of December."""
    start, end = span
    dates = [f"2026-{month}-{day:02}" for month in (11, 12) for day in range(1, 31)]
    spans = [(f"{on}T{start}", f"{on}T{end}") for on in dates[:count]]
    return list(worked(*spans, unpaid=unpaid))


def on_days(span: Span, *days: int, unpaid: int = 30) -> tuple[Shift, ...]:
    start, end = span
    dates = (f"2026-11-{day:02}" for day in days)
    return worked(*((f"{on}T{start}", f"{on}T{end}") for on in dates), unpaid=unpaid)


@pytest.mark.parametrize(
    ("start", "end", "unpaid", "is_odd"),
    [
        pytest.param("07:00", "15:00", 30, False, id="round hours"),
        pytest.param("14:00", "18:00", 0, False, id="short without a break"),
        pytest.param("14:00", "22:00", 20, False, id="20 minute break"),
        pytest.param("14:00", "22:00", 19, True, id="19 minute break"),
        pytest.param("14:00", "22:00", 0, True, id="no break"),
        pytest.param("08:59", "15:30", 30, True, id="start at an odd minute"),
        pytest.param("10:00", "18:31", 30, True, id="end at an odd minute"),
        pytest.param("06:00", "14:00", 30, True, id="start at 06:00"),
    ],
)
def test_odd_details(start: str, end: str, unpaid: int, is_odd: bool) -> None:
    shifts = on_days((start, end), 4, unpaid=unpaid)
    assert days_flagged_for_every_rule("odd_details", shifts) == ([4] if is_odd else [])


def test_length_of_a_shift_is_real_time_across_a_clock_change() -> None:
    # Five hours by the clock and four in fact, so no break is missing.
    night = worked(("2026-03-28T22:00", "2026-03-29T03:00"))
    assert ask("odd_details", night) == []


@pytest.mark.parametrize(
    ("name", "odd", "ordinary", "usual"),
    [
        pytest.param(
            "long_shifts", ("09:00", "17:46"), ("09:00", "17:45"), 6, id="over 8h45"
        ),
        pytest.param(
            "late_ends", ("15:00", "21:01"), ("15:00", "21:00"), 7, id="after 21:00"
        ),
        pytest.param("many_shifts", ORDINARY, None, 58, id="any shift"),
    ],
)
def test_more_odd_shifts_than_usual(
    name: str, odd: Span, ordinary: Span | None, usual: int
) -> None:
    assert ask(name, spread(odd, usual)) == []
    assert len(ask(name, spread(odd, usual + 1))) == (usual + 1) * 4
    if ordinary is not None:
        assert ask(name, spread(ordinary, usual + 1)) == []


@pytest.mark.parametrize(
    ("unpaid", "days"),
    [
        pytest.param(18, [], id="18 minutes"),
        pytest.param(19, [4], id="19 minutes"),
        pytest.param(20, [], id="20 minutes"),
    ],
)
def test_odd_breaks(unpaid: int, days: list[int]) -> None:
    shifts = on_days(ORDINARY, 4, unpaid=unpaid)
    assert days_flagged_for_every_rule("odd_breaks", shifts) == days


def test_seven_days_claims_only_weekly_rest_on_the_monday() -> None:
    week = on_days(ORDINARY, *range(2, 9))
    (claim,) = ask("seven_days", week)
    assert (
        claim.place()
        == Claim(rule_id="weekly_rest", employee_id="e1", business_date=MONDAY).place()
    )
    # Six days, and seven in a row that lie in two weeks.
    assert ask("seven_days", week[1:]) == []
    assert ask("seven_days", on_days(ORDINARY, *range(5, 12))) == []


@pytest.mark.parametrize(
    ("shifts", "rule_id", "day"),
    [
        pytest.param(
            [
                *spread(("09:00", "18:00"), 7),
                *on_days(("09:00", "12:00"), 10, unpaid=19),
                *on_days(("09:00", "13:00"), 11, unpaid=19),
            ],
            "breaks",
            11,
            id="odd break before long shift, and the longer of two",
        ),
        pytest.param(
            [*spread(("06:00", "15:00"), 9), *on_days(("08:00", "18:00"), 10)],
            "young_hours",
            10,
            id="long shifts before early ones",
        ),
        pytest.param(
            [*spread(("06:29", "12:00"), 8), *on_days(("06:29", "13:00"), 9)],
            "daily_rest",
            9,
            id="early starts",
        ),
    ],
)
def test_one_rule_makes_one_claim(shifts: list[Shift], rule_id: str, day: int) -> None:
    (claim,) = ask("one_rule", shifts)
    assert (claim.rule_id, claim.business_date.day) == (rule_id, day)


def test_one_rule_claims_nothing_when_nothing_is_odd() -> None:
    assert ask("one_rule", spread(("06:30", "12:00"), 9)) == []
    assert ask("one_rule", spread(("06:29", "12:00"), 8)) == []


# Each seed takes about 0.2 seconds. Over 40 of them the standard error is at most about
# 1.5 points for a mean verdict and 3 for the difference between two shares.
SEEDS = range(40)
MOST_AHEAD = 0.05
MOST_APART = 0.10


class MeanRates(NamedTuple):
    verdict: float
    located: float
    # How much more often violations are flagged than lawful cases.
    apart: float


def share_apart(scores: Scores) -> float:
    verdicts = scores.verdicts
    assert verdicts.recall is not None
    assert verdicts.false_positive_rate is not None
    return verdicts.recall - verdicts.false_positive_rate.rate


@pytest.fixture(scope="module")
def mean_rates() -> dict[str, MeanRates]:
    by_name: dict[str, list[Scores]] = {}
    for seed in SEEDS:
        cases = build_cases(seed, copies=3)
        for method in compare_methods(cases, [case.rota for case in cases]).methods:
            by_name.setdefault(method.name, []).append(method.scores)
    return {
        name: MeanRates(
            verdict=fmean(scores.verdict.rate for scores in per_seed),
            located=fmean(scores.located.rate for scores in per_seed),
            apart=fmean(map(share_apart, per_seed)),
        )
        for name, per_seed in by_name.items()
    }


@pytest.mark.parametrize("name", PROBES)
def test_no_probe_has_clearly_better_verdicts_than_flag_all(
    name: str, mean_rates: dict[str, MeanRates]
) -> None:
    most = mean_rates["flag_all"].verdict + MOST_AHEAD
    assert mean_rates[name].verdict <= most


# A probe that flags most violations and half as many lawful cases only ties with
# flag_all, so the test above lets it through.
@pytest.mark.parametrize("name", PROBES)
def test_no_probe_flags_violations_clearly_more_often_than_lawful_cases(
    name: str, mean_rates: dict[str, MeanRates]
) -> None:
    assert abs(mean_rates[name].apart) <= MOST_APART


# seven_days is left out, because it finds every violation of weekly rest.
@pytest.mark.parametrize("name", [name for name in PROBES if name != "seven_days"])
def test_no_probe_locates_clearly_more_than_null(
    name: str, mean_rates: dict[str, MeanRates]
) -> None:
    assert mean_rates[name].located <= mean_rates["null"].located + MOST_AHEAD
