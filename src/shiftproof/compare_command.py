"""What the compare commands of all suites share."""

from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import TypeVar

import typer

from shiftproof.case_set import MANIFEST, shortened
from shiftproof.command_io import (
    ExitCode,
    read_input,
    refuse,
    refuse_unknown_set,
    require_same_set,
)
from shiftproof.paired_report import render_paired
from shiftproof.scoring.answers import Meta
from shiftproof.scoring.attempts import AttemptedPredictions, at_first, read_attempts
from shiftproof.scoring.paired import Verdict, compare_paired
from shiftproof.scoring.sides import Side

AnswerT = TypeVar("AnswerT")


def _set_of(file: Path, meta: Meta | None) -> str:
    if meta is None or meta.set is None:
        refuse_unknown_set(file)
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


def _first_answers(
    file: Path,
    final: AttemptedPredictions[AnswerT],
    read: Callable[[object], AnswerT],
) -> AttemptedPredictions[AnswerT]:
    first = at_first(final, read)
    if first is None:
        refuse(f"{file} does not say what the first attempts were")
    return first


def read_attempts_to_compare(
    key_file: Path,
    files: tuple[Path, Path],
    read: Callable[[object], AnswerT],
    first_attempt: bool,
) -> tuple[AttemptedPredictions[AnswerT], AttemptedPredictions[AnswerT]]:
    """For the suites in which a model may try again. The final answers are usual."""
    a_file, b_file = files
    a, b = (read_input(each, partial(read_attempts, read=read)) for each in files)
    require_one_set(key_file, (a_file, a.meta), (b_file, b.meta))
    if not first_attempt:
        return a, b
    return _first_answers(a_file, a, read), _first_answers(b_file, b, read)


def level_of(first_attempt: bool) -> str:
    return "the first attempt" if first_attempt else "the final attempt"


def print_comparison(sides: tuple[Side, Side], level: str, fail_if_worse: bool) -> None:
    a, b = sides
    comparison = compare_paired(a.passed, b.passed)
    typer.echo(render_paired(a, b, comparison, level), nl=False)
    if fail_if_worse and comparison.verdict() is Verdict.A_IS_BETTER:
        raise typer.Exit(ExitCode.WORSE)
