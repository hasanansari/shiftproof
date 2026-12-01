import re
from pathlib import Path

import pytest

from tests.decision_index import DECISIONS, decisions_in
from tests.documents import DOCUMENTS, ROOT, name_of

SECTION_OF = {
    decision.number: decision.anchor()
    for decision in decisions_in(DECISIONS.read_text(encoding="utf-8"))
}
ASSUMPTIONS = re.findall(
    r"^## (A\d+)\.", (ROOT / "ASSUMPTIONS.md").read_text(encoding="utf-8"), re.M
)
SOURCES = [
    path
    for folder in ("src", "tests", "experiments")
    for pattern in ("*.py", "*.yaml")
    for path in (ROOT / folder).rglob(pattern)
]
each_document = pytest.mark.parametrize("document", DOCUMENTS, ids=name_of)


def anchors_of(document: Path) -> set[str]:
    """The names that GitHub gives to the headings of a document."""
    headings = re.findall(r"^#+ (.+)$", document.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w -]", "", each).lower().replace(" ", "-") for each in headings}


def leads_nowhere(document: Path, link: str) -> bool:
    name, _, anchor = link.partition("#")
    target = document.parent / name if name else document
    if not target.exists():
        return True
    return bool(anchor) and anchor not in anchors_of(target)


@each_document
def test_every_relative_link_leads_somewhere(document: Path) -> None:
    links = re.findall(r"\]\(([^)\s]+)\)", document.read_text(encoding="utf-8"))
    relative = [link for link in links if "://" not in link]
    assert [link for link in relative if leads_nowhere(document, link)] == []


@each_document
def test_every_link_by_name_has_its_address(document: Path) -> None:
    text = document.read_text(encoding="utf-8")
    used = re.findall(r"\]\[([^\]]+)\]", text)
    assert {*used} == {*re.findall(r"^\[([^\]]+)\]: \S+$", text, re.M)}


@each_document
def test_a_link_to_a_decision_goes_to_its_section(document: Path) -> None:
    links = re.findall(
        r"\[([^\]]+)\]\([^)#]*DECISIONS\.md#([^)]+)\)",
        document.read_text(encoding="utf-8"),
    )
    for words, anchor in links:
        sections = {SECTION_OF.get(int(each)) for each in re.findall(r"\d+", words)}
        assert sections == {anchor}, words


def decisions_cited(pattern: str, text: str) -> set[int]:
    lists = re.findall(pattern.replace("IDS", r"(\d+(?:(?:,| and| to) \d+)*)"), text)
    return {int(each) for each in re.findall(r"\d+", " ".join(lists))}


def test_every_decision_and_assumption_that_is_cited_exists() -> None:
    texts = [path.read_text(encoding="utf-8") for path in (*DOCUMENTS, *SOURCES)]
    for text in texts:
        assert decisions_cited(r"\bdecisions? IDS", text) <= {*SECTION_OF}
        assert {*re.findall(r"\bA\d+\b", text)} <= {*ASSUMPTIONS}


def test_every_decision_that_another_one_cites_exists() -> None:
    cited = decisions_cited(r"\(IDS\)", DECISIONS.read_text(encoding="utf-8"))
    assert cited
    assert cited <= {*SECTION_OF}
