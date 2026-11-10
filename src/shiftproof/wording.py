"""Turns input that came from outside into text that is safe to print."""

from pydantic import ValidationError
from pydantic_core import ErrorDetails


def on_one_line(text: str) -> str:
    # Ids and field names come from input files and may contain line breaks.
    return " ".join(text.split())


def _error_line(error: ErrorDetails) -> str:
    path = ".".join(map(str, error["loc"]))
    message = error["msg"].removeprefix("Value error, ")
    # An error about the document as a whole, or about its JSON, has no path.
    return on_one_line(f"{path}: {message}" if path else message)


def describe_invalid(error: ValidationError) -> str:
    return "\n".join(map(_error_line, error.errors()))
