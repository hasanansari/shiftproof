from tests.decision_index import DECISIONS, decisions_in, with_index


def test_the_index_has_every_decision() -> None:
    document = DECISIONS.read_text(encoding="utf-8")
    assert document == with_index(document), (
        "the index in docs/DECISIONS.md is out of date. To write it again: "
        "uv run python -m tests.decision_index"
    )


def test_the_ids_have_no_gap_and_no_repeat() -> None:
    """The index is a numbered list, so it could not show either."""
    decisions = decisions_in(DECISIONS.read_text(encoding="utf-8"))
    ids = [decision.number for decision in decisions]
    assert ids == list(range(1, len(ids) + 1))


def test_the_index_is_in_order_of_the_ids_and_names_the_section() -> None:
    document = (
        "<!-- index:start -->\n<!-- index:end -->\n"
        "## Time and ages\n\n**2.** Times are UTC. A reason.\n\n"
        "## Rules\n\n**1.** One rule. Superseded by 3.\n\n"
        "**3.** Two rules. Superseded by 4 for the last sentence.\n"
    )
    _, index = with_index(document).split("start -->\n")
    assert index.startswith(
        "1. One rule. Superseded by 3 ([Rules](#rules))\n"
        "2. Times are UTC ([Time and ages](#time-and-ages))\n"
        "3. Two rules ([Rules](#rules))\n"
        "<!-- index:end -->\n"
    )
