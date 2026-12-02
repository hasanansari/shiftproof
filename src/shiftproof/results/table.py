"""Turns stored results into the Markdown tables of the README."""

from collections.abc import Iterable, Sequence
from html import escape

from shiftproof.case_set import shortened
from shiftproof.results.check import StoredResult, StoredSet
from shiftproof.results.rows import Row
from shiftproof.results.store import ResultError, slug
from shiftproof.scoring.answers import Meta
from shiftproof.wording import counted, on_one_line

NO_RESULTS = "No results have been added yet.\n"
START, END = "<!-- results:start -->\n", "<!-- results:end -->"


def _limits(meta: Meta, cases: int) -> list[str]:
    most = meta.most_attempts()
    attempts = [f"up to {counted(most, 'attempt', 'attempts')}"] if most else []
    tokens = [f"token limit {meta.max_tokens:,}"] if meta.max_tokens else []
    asked = [f"{meta.cases} of {cases} cases"] if meta.cases < cases else []
    return [*attempts, *tokens, *asked]


def _row_of(result: StoredResult, cases: int) -> Row:
    meta = result.meta
    name = [meta.model, f"prompt {meta.prompt_version}", *_limits(meta, cases)]
    return Row(", ".join(name), meta.rules, meta.epochs, result.cells)


def _in_order(results: Iterable[StoredResult]) -> list[StoredResult]:
    return sorted(
        results, key=lambda each: (slug(each.meta.model), each.meta.rules, each.path)
    )


def _plain(text: str) -> str:
    # Some of it comes from files. It must not end a cell, or the block that the table
    # has in the README.
    return escape(on_one_line(text), quote=False).replace("|", r"\|")


def _line(cells: Iterable[str]) -> str:
    return f"| {' | '.join(map(_plain, cells))} |"


def _heading(stored: StoredSet) -> str:
    manifest = stored.manifest
    return _plain(
        f"Suite {manifest.suite.upper()}, seed {manifest.seed}, "
        f"{counted(manifest.copies, 'copy', 'copies')}, "
        f"{counted(len(stored.rebuilt.cases), 'case', 'cases')}, "
        f"generator {manifest.generator}, "
        f"fingerprint {shortened(manifest.fingerprint)}, with 95% intervals"
    )


def _render_set(stored: StoredSet) -> str:
    columns = ("model or method", "rules", "runs", *stored.rebuilt.columns)
    rows = [
        *(
            _row_of(each, len(stored.rebuilt.cases))
            for each in _in_order(stored.results)
        ),
        *stored.rebuilt.methods(),
    ]
    lines = [
        _heading(stored),
        "",
        _line(columns),
        _line(["---"] * len(columns)),
        *(_line([row.name, row.rules, str(row.runs), *row.cells]) for row in rows),
    ]
    return "\n".join(lines) + "\n"


def render_results(sets: Sequence[StoredSet]) -> str:
    with_results = [stored for stored in sets if stored.results]
    return "\n".join(map(_render_set, with_results)) or NO_RESULTS


def put_into(document: str, tables: str) -> str:
    """Replaces what is between the two markers of a document."""
    before, start, rest = document.partition(START)
    _, end, after = rest.partition(END)
    if not start or not end:
        raise ResultError("the markers for the table of results are missing")
    return "".join((before, start, tables, end, after))
