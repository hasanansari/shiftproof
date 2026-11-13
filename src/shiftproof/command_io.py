"""What all commands share: exit codes, files, and how they refuse."""

from collections.abc import Callable
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import NoReturn, TypeVar

import typer
from pydantic import ValidationError

from shiftproof.wording import describe_invalid

ParsedT = TypeVar("ParsedT")


class ExitCode(IntEnum):
    NO_VIOLATION = 0
    VIOLATION = 1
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


def is_in_use(directory: Path) -> bool:
    return directory.exists() and any(directory.iterdir())


def read_input(path: Path, parse: Callable[[bytes], ParsedT]) -> ParsedT:
    # A command that reads several files has to say which one is wrong.
    try:
        return parse(path.read_bytes())
    except OSError as error:
        refuse(f"cannot read {path}: {error.strerror}")
    except ValidationError as error:
        refuse(f"{path} is not valid\n{describe_invalid(error)}")
