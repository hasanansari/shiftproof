"""The scripts in experiments/ still run, and the documents still make their claims."""

import re
from types import ModuleType

import compare_power
import interval_coverage
import probe_means
import probe_shares
import pytest
import random_cover
from measurement import Claim, run

SCRIPTS = [interval_coverage, compare_power, random_cover, probe_means, probe_shares]
CLAIMS = [
    claim for script in SCRIPTS for claims in script.CLAIMS.values() for claim in claims
]


@pytest.mark.parametrize("script", SCRIPTS, ids=lambda script: script.__name__)
def test_a_quick_run_prints_every_number_with_its_claims(
    script: ModuleType, capsys: pytest.CaptureFixture[str]
) -> None:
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
