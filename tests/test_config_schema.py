from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from shiftproof.config.schema import JurisdictionConfig

Change = tuple[tuple[str | int, ...], object]
FIRST_DAILY_REST = ("daily_rest", 0)
UNREAD = {"citation": "Invented Act", "url": "https://example.invalid/act"}
READ = UNREAD | {"accessed": date(2000, 1, 2)}


def apply(document: dict[str, Any], change: Change) -> None:
    (*parents, leaf), value = change
    node: Any = document
    for key in parents:
        node = node[key]
    node[leaf] = value


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(
            ((*FIRST_DAILY_REST, "parameters", "adult_min_hours"), -1),
            "greater than 0",
            id="negative hours",
        ),
        pytest.param(
            (("breaks", 0, "parameters", "adult", 0, "break_minutes"), -5),
            "greater than 0",
            id="negative break",
        ),
        pytest.param(
            ((*FIRST_DAILY_REST, "parameters", "adult_min_hour"), 5),
            "Extra inputs are not permitted",
            id="unknown field",
        ),
        pytest.param(
            (("night_work",), []), "Extra inputs are not permitted", id="unknown group"
        ),
        pytest.param(
            (("daily_rest", 1, "effective_from"), date(2000, 1, 1)),
            "one per effective_from",
            id="duplicate effective_from",
        ),
        pytest.param(
            (("daily_rest", 2, "effective_from"), date(2005, 1, 1)),
            "oldest first",
            id="unsorted entries",
        ),
        pytest.param(
            (("daily_rest", 1, "source", "accessed"), date(2026, 1, 1)),
            "accessed must be unset if UNVERIFIED",
            id="accessed on UNVERIFIED",
        ),
        pytest.param(
            ((*FIRST_DAILY_REST, "source", "accessed"), None),
            "set otherwise",
            id="no accessed on IN_FORCE",
        ),
        pytest.param(
            ((*FIRST_DAILY_REST, "source"), {"adult": READ, "young": UNREAD}),
            "set otherwise",
            id="no accessed on one of two sources",
        ),
        pytest.param(
            ((*FIRST_DAILY_REST, "source"), {"adult": UNREAD, "young": READ}),
            "set otherwise",
            id="no accessed on the other of two sources",
        ),
        pytest.param(
            (("weekly_rest", 0, "parameters", "adult", 1, "period_days"), 10),
            "should be a multiple of 7",
            id="rest period of ten days",
        ),
        pytest.param((("daily_rest",), []), "at least 1 item", id="empty group"),
        pytest.param((("jurisdiction",), "zz"), "should match pattern", id="bad code"),
    ],
)
def test_schema_rejects(
    zz_document: dict[str, Any], change: Change, message: str
) -> None:
    apply(zz_document, change)
    with pytest.raises(ValidationError, match=message):
        JurisdictionConfig.model_validate(zz_document)
