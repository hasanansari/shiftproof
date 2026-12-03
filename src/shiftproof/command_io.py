"""What all commands share: exit codes, files, prices, and how they refuse."""

from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import NoReturn, TypeVar

import typer
from pydantic import ValidationError

from shiftproof.case_set import (
    MANIFEST,
    Manifest,
    Suite,
    manifest_of,
    set_fingerprint,
    shortened,
)
from shiftproof.report_lines import render_as_json
from shiftproof.scoring.answers import Meta, NoAnswersError, Tokens
from shiftproof.scoring.settings import Effort, Settings
from shiftproof.scoring.usage import Prices
from shiftproof.wording import describe_invalid

ParsedT = TypeVar("ParsedT")


class ExitCode(IntEnum):
    NO_VIOLATION = 0
    VIOLATION = 1
    WORSE = 1
    NOT_VERIFIED = 1
    NOT_JUDGED = 2


class OutputFormat(StrEnum):
    TEXT = "text"
    JSON = "json"


def refuse(message: str) -> NoReturn:
    typer.echo(message, err=True)
    raise typer.Exit(ExitCode.NOT_JUDGED)


def write(text: str, out: Path | None) -> None:
    if out is None:
        typer.echo(text, nl=False)
        return
    try:
        out.write_text(text, encoding="utf-8", newline="\n")
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")


def write_manifest(case_directory: Path, suite: Suite, seed: int, copies: int) -> None:
    manifest = manifest_of(case_directory, suite, seed, copies)
    write(render_as_json(manifest), case_directory.with_name(MANIFEST))


def require_unused(directory: Path) -> None:
    if directory.exists() and any(directory.iterdir()):
        refuse(f"{directory} is not empty")


def read_input(path: Path, parse: Callable[[bytes], ParsedT]) -> ParsedT:
    # A command that reads several files has to say which one is wrong.
    try:
        return parse(path.read_bytes())
    except OSError as error:
        refuse(f"cannot read {path}: {error.strerror}")
    except ValidationError as error:
        refuse(f"{path} is not valid\n{describe_invalid(error)}")


def _require_set(made_on: str, key_file: Path, complaint: str) -> None:
    manifest_file = key_file.with_name(MANIFEST)
    if not manifest_file.exists():
        _say_not_verified(f"there is no {MANIFEST} next to the key")
        return
    of_the_key = read_input(manifest_file, Manifest.model_validate_json).fingerprint
    if made_on != of_the_key:
        refuse(
            f"{complaint}: their fingerprint is {shortened(made_on)}, "
            f"and the set of the key has {shortened(of_the_key)}"
        )


def _say_not_verified(reason: str) -> None:
    typer.echo(f"set not verified: {reason}", err=True)


def refuse_unknown_set(answers_file: Path) -> NoReturn:
    refuse(
        f"{answers_file} does not say which set it was made on. Use a file from this "
        "version, or run export again if the log is from this version"
    )


def require_same_set(meta: Meta | None, key_file: Path) -> None:
    """Refuses answers to another set, and says so if that cannot be known."""
    if meta is None or meta.set is None:
        _say_not_verified("the answers do not say which set they were made on")
        return
    _require_set(meta.set, key_file, "the answers were made on another set")


def verified_fingerprint(case_directory: Path) -> str:
    """Refuses case files that have changed since their manifest was written."""
    fingerprint = set_fingerprint(case_directory)
    complaint = f"the files in {case_directory} have changed since they were written"
    _require_set(fingerprint, case_directory.with_name(MANIFEST), complaint)
    return fingerprint


def prices_from(price_in: float | None, price_out: float | None) -> Prices | None:
    if price_in is None and price_out is None:
        return None
    if price_in is None or price_out is None:
        refuse("--price-in and --price-out go together")
    return Prices(input=price_in, output=price_out)


def settings_for(
    epochs: int,
    max_tokens: int | None,
    reasoning_effort: Effort | None,
    temperature: float | None,
    sampling_seed: int | None,
) -> Settings:
    if sampling_seed is not None and epochs > 1:
        refuse("--sampling-seed needs --epochs 1, every epoch would get the same seed")
    try:
        return Settings(
            max_tokens=max_tokens,
            reasoning_effort=reasoning_effort,
            temperature=temperature,
            sampling_seed=sampling_seed,
        )
    except ValidationError as error:
        # The command line takes nan for a number between 0 and 2.
        refuse(describe_invalid(error))


def require_token_counts(
    answers_file: Path, tokens: Sequence[Tokens] | None, prices: Prices | None
) -> None:
    if prices and not tokens:
        refuse(f"{answers_file} has no token counts to price")


@contextmanager
def needing_inspect() -> Iterator[None]:
    try:
        yield
    except ModuleNotFoundError as error:
        refuse(f"{error}. To install what this command needs: uv sync --extra eval")
    except NoAnswersError as error:
        refuse(str(error))
