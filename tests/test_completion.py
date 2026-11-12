import json

import pytest

from shiftproof.scoring.answers import Claims, NoAnswer, read_answer
from shiftproof.scoring.completion import object_in

CLAIM = {"rule_id": "breaks", "employee_id": "e03", "business_date": "2026-11-05"}
REPLY = json.dumps({"claims": [CLAIM]})
SPREAD_OUT = json.dumps({"claims": [CLAIM]}, indent=2)


@pytest.mark.parametrize(
    "completion",
    [
        pytest.param(REPLY, id="plain JSON"),
        pytest.param(f"\n  {SPREAD_OUT}\n\n", id="blank space around it"),
        pytest.param(f"```json\n{SPREAD_OUT}\n```", id="a fenced block"),
        pytest.param(f"```\n{REPLY}\n```\n", id="a fenced block without a language"),
        pytest.param(f"```json \r\n{REPLY}\r\n```", id="Windows line ends"),
    ],
)
def test_a_completion_that_is_one_object_is_read(completion: str) -> None:
    assert object_in(completion) == {"claims": [CLAIM]}
    answer = read_answer(completion)
    assert isinstance(answer, Claims)
    assert [claim.employee_id for claim in answer.claims] == ["e03"]


@pytest.mark.parametrize(
    "completion",
    [
        pytest.param("", id="empty"),
        pytest.param(" \n", id="blank"),
        pytest.param("The rota is lawful.", id="no JSON"),
        pytest.param(f"The answer is:\n{REPLY}", id="prose before the object"),
        pytest.param(f"{REPLY}\nEveryone else is fine.", id="prose after the object"),
        pytest.param(
            f"The answer is:\n```json\n{REPLY}\n```", id="prose before a fenced block"
        ),
        pytest.param(
            f"```json\n{REPLY}\n```\nAll done.", id="prose after a fenced block"
        ),
        pytest.param(f"{REPLY}\n{REPLY}", id="two objects"),
        pytest.param(
            f"```json\n{REPLY}\n```\n```json\n{REPLY}\n```", id="two fenced blocks"
        ),
        pytest.param(REPLY[:-5], id="cut short"),
        pytest.param(f"```json\n{REPLY}", id="a fence that is never closed"),
        pytest.param(f"[{REPLY}]", id="a list"),
        pytest.param(json.dumps(REPLY), id="an object quoted as a string"),
        pytest.param("null", id="null"),
        pytest.param('{"claims": NaN}', id="NaN, which is not JSON"),
        pytest.param('{"claims": ' + "[" * 100_000, id="endless brackets"),
    ],
)
def test_anything_else_is_no_answer(completion: str) -> None:
    with pytest.raises(ValueError, match=r"^not one JSON object: "):
        object_in(completion)
    answer = read_answer(completion)
    assert isinstance(answer, NoAnswer)
    assert answer.reason.startswith("not one JSON object: ")


def test_an_object_of_the_wrong_shape_is_read_and_is_no_answer() -> None:
    completion = '{"violations": []}'
    assert object_in(completion) == {"violations": []}
    assert read_answer(completion) == NoAnswer(
        reason="claims: Field required\nviolations: Extra inputs are not permitted"
    )
