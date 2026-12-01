"""The scripts in experiments/ still run, and the documents still make their claims."""

import re
from datetime import date
from types import ModuleType

import compare_power
import interval_coverage
import probe_means
import probe_shares
import pytest
import random_cover
import single_features
import stumps
from measurement import Claim, run

from shiftproof.model import Rota
from tests.builders import worked, worker
from tests.documents import ROOT

SCRIPTS = [
    interval_coverage,
    compare_power,
    random_cover,
    probe_means,
    probe_shares,
    single_features,
    stumps,
]
CLAIMS = [
    claim for script in SCRIPTS for claims in script.CLAIMS.values() for claim in claims
]


def test_no_script_is_left_out() -> None:
    files = {path.stem for path in (ROOT / "experiments").glob("*.py")}
    assert files - {"measurement"} == {script.__name__ for script in SCRIPTS}


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda script: script.__name__)
def test_a_quick_run_prints_every_number_with_its_claims(
    script: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
    if script is stumps:
        pytest.importorskip("sklearn")
    run(script.measure, script.CLAIMS, ["--quick"])
    printed = capsys.readouterr().out
    assert printed.startswith("quick run, too small to say anything about a claim\n")
    for name, claims in script.CLAIMS.items():
        _, after = printed.split(f"\n{name}: ")
        lines = after.splitlines()[1 : len(claims) + 1]
        assert lines == [
            f"    claimed: {claim.number} in {claim.document}, line {claim.lines()[0]}"
            for claim in claims
        ]


@pytest.mark.parametrize("claim", CLAIMS, ids=lambda claim: claim.words)
def test_the_document_still_makes_the_claim(claim: Claim) -> None:
    number = claim.number.removesuffix("%")
    assert re.search(rf"\b{re.escape(number)}\b", claim.words, re.IGNORECASE)
    assert len(claim.lines()) == 1, f"{claim.document} no longer says {claim.words!r}"


def test_the_stumps_get_the_95_features_that_the_decision_counts() -> None:
    assert len(stumps.SURFACE_FEATURES) == 95


def test_a_tie_is_half_a_win_in_a_ranking() -> None:
    assert single_features.how_often_higher([2, 1], [1, 0]) == 3.5 / 4
    assert single_features.how_often_higher([1, 1], [1]) == 0.5


def test_what_the_stumps_see_of_a_rota() -> None:
    nights = worked(
        ("2026-11-02T22:00", "2026-11-03T06:30"),
        ("2026-11-03T18:00", "2026-11-04T02:00"),
        unpaid=20,
    )
    evening = worked(("2026-11-03T17:15", "2026-11-03T21:00"), employee_id="e2")
    young = worker(born=date(2010, 1, 1), employee_id="e2")
    rota = Rota(id="r1", employees=(worker(), young), shifts=(*evening, *nights))
    seen = stumps.surface_of(rota)
    assert seen.lengths == [225, 480, 510]
    assert seen.breaks == [0, 20, 20]
    assert seen.starts == [17 * 60 + 15, 18 * 60, 22 * 60]
    assert seen.ends == [2 * 60, 6 * 60 + 30, 21 * 60]
    assert (seen.shifts_in_a_week, seen.shifts_on_a_day) == ([1, 2], [1, 2])
    assert seen.gaps == [11 * 60 + 30]
    assert seen.ages[0] == 16
