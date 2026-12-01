"""The documents that tests read."""

from pathlib import Path

ROOT = Path(__file__).parents[1]
FOLDERS = ("docs", "experiments", "results")
DOCUMENTS = [
    *(ROOT / name for name in ("README.md", "ASSUMPTIONS.md", "LEGAL_SOURCES.md")),
    *(path for folder in FOLDERS for path in sorted((ROOT / folder).rglob("*.md"))),
]


def name_of(document: Path) -> str:
    return document.relative_to(ROOT).as_posix()
