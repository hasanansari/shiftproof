import json
from datetime import date

import pytest
from pydantic import ValidationError

from shiftproof.scoring.answers import Claim, Claims, NoAnswer, read_predictions

RIGHT = {"rule_id": "breaks", "employee_id": "e03", "business_date": "2026-11-05"}


def predictions(*runs: dict[str, object]) -> bytes:
    return json.dumps({"runs": [{"cases": run} for run in runs]}).encode()


def test_claims_are_read_with_their_explanation() -> None:
    entry = {"claims": [RIGHT | {"explanation": "no break\nat all"}]}
    (run,) = read_predictions(predictions({"case-001": entry}))
    claim = Claim(
        rule_id="breaks",
        employee_id="e03",
        business_date=date(2026, 11, 5),
        explanation="no break\nat all",
    )
    assert run == {"case-001": Claims(claims=(claim,))}


def test_repeated_claims_collapse_to_the_first() -> None:
    another_day = RIGHT | {"business_date": "2026-11-06"}
    repeated = [RIGHT | {"explanation": "first"}, another_day, RIGHT, another_day]
    (run,) = read_predictions(predictions({"case-001": {"claims": repeated}}))
    answer = run["case-001"]
    assert isinstance(answer, Claims)
    said = [(each.business_date.day, each.explanation) for each in answer.claims]
    assert said == [(5, "first"), (6, None)]


@pytest.mark.parametrize(
    ("entry", "reason"),
    [
        pytest.param(7, "Input should be a valid dictionary", id="a number"),
        pytest.param(None, "Input should be a valid dictionary", id="null"),
        pytest.param({}, "claims: Field required", id="no claims"),
        pytest.param({"claims": "none"}, "claims: Input should be", id="a string"),
        pytest.param(
            {"claims": [RIGHT | {"rule_id": "lunch"}]},
            "claims.0.rule_id: unknown rule 'lunch', expected one of "
            "['breaks', 'daily_rest', 'weekly_rest', 'young_hours']",
            id="unknown rule",
        ),
        pytest.param(
            {"claims": [RIGHT, RIGHT | {"business_date": "5 November"}]},
            "claims.1.business_date: Input should be a valid date",
            id="one bad date among good claims",
        ),
        pytest.param(
            {"claims": [RIGHT | {"severity": "VIOLATION"}]},
            "claims.0.severity: Extra inputs are not permitted",
            id="unknown field",
        ),
    ],
)
def test_malformed_entry_costs_only_its_own_case(entry: object, reason: str) -> None:
    good: dict[str, object] = {"claims": []}
    document = predictions({"case-001": entry, "case-002": good})
    (run,) = read_predictions(document)
    malformed = run["case-001"]
    assert isinstance(malformed, NoAnswer)
    assert malformed.reason.startswith(reason)
    assert run["case-002"] == Claims(claims=())


@pytest.mark.parametrize(
    "document",
    [
        pytest.param(b"{", id="not JSON"),
        pytest.param(b"[]", id="a list"),
        pytest.param(b"{}", id="no runs"),
        pytest.param(b'{"runs": []}', id="an empty list of runs"),
        pytest.param(b'{"runs": [{"case-001": {"claims": []}}]}', id="no cases"),
        pytest.param(b'{"runs": [{"cases": []}]}', id="cases in a list"),
    ],
)
def test_file_without_the_right_frame_is_rejected(document: bytes) -> None:
    with pytest.raises(ValidationError):
        read_predictions(document)
