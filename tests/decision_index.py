"""Makes the index in docs/DECISIONS.md from the first sentence of each decision.

To write it: uv run python -m tests.decision_index
"""

import re
from pathlib import Path
from typing import NamedTuple

DECISIONS = Path(__file__).parents[1] / "docs" / "DECISIONS.md"
START, END = "<!-- index:start -->\n", "<!-- index:end -->\n"
SECTION = "## "
DECISION = re.compile(r"\*\*(\d+)\.\*\* (.+)")
# One that is superseded in part says for which part and still holds for the rest.
SUPERSEDED = re.compile(r"Superseded by (\d+)[.,]")


class Decision(NamedTuple):
    number: int
    text: str
    section: str

    def anchor(self) -> str:
        return self.section.lower().replace(" ", "-")

    def index_line(self) -> str:
        first_sentence = self.text.split(". ")[0].removesuffix(".")
        superseded = SUPERSEDED.search(self.text)
        note = f". Superseded by {superseded[1]}" if superseded else ""
        link = f"[{self.section}](#{self.anchor()})"
        return f"{self.number}. {first_sentence}{note} ({link})\n"


def decisions_in(document: str) -> list[Decision]:
    """In order of their ids, whatever section they are in."""
    found, section = [], ""
    for line in document.splitlines():
        if line.startswith(SECTION):
            section = line.removeprefix(SECTION)
        if decision := DECISION.match(line):
            found.append(Decision(int(decision[1]), decision[2], section))
    return sorted(found)


def with_index(document: str) -> str:
    before, _, rest = document.partition(START)
    _, _, after = rest.partition(END)
    index = "".join(decision.index_line() for decision in decisions_in(after))
    return f"{before}{START}{index}{END}{after}"


if __name__ == "__main__":
    written = with_index(DECISIONS.read_text(encoding="utf-8"))
    DECISIONS.write_text(written, encoding="utf-8", newline="\n")
