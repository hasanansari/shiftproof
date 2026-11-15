"""What the compare commands of all suites share."""

from pathlib import Path

import typer

from shiftproof.case_set import MANIFEST, shortened
from shiftproof.command_io import ExitCode, refuse, require_same_set
from shiftproof.paired_report import render_paired
from shiftproof.scoring.answers import Meta
from shiftproof.scoring.paired import Verdict, compare_paired
from shiftproof.scoring.sides import Side


def _set_of(file: Path, meta: Meta | None) -> str:
    if meta is None or meta.set is None:
        refuse(
            f"{file} does not say which set it was made on. Use a file from this "
            "version, or run export again if the log is from this version"
        )
    return meta.set


def require_one_set(
    key_file: Path, a: tuple[Path, Meta | None], b: tuple[Path, Meta | None]
) -> None:
    """Refuses to compare unless both files and the key are known to be of one set."""
    set_of_a, set_of_b = _set_of(*a), _set_of(*b)
    if set_of_a != set_of_b:
        refuse(
            f"{a[0]} and {b[0]} were made on different sets, "
            f"{shortened(set_of_a)} and {shortened(set_of_b)}"
        )
    if not key_file.with_name(MANIFEST).exists():
        refuse(f"there is no {MANIFEST} next to {key_file} to say which set it is for")
    require_same_set(a[1], key_file)


def print_comparison(sides: tuple[Side, Side], level: str, fail_if_worse: bool) -> None:
    a, b = sides
    comparison = compare_paired(a.passed, b.passed)
    typer.echo(render_paired(a, b, comparison, level), nl=False)
    if fail_if_worse and comparison.verdict() is Verdict.A_IS_BETTER:
        raise typer.Exit(ExitCode.WORSE)
