"""Reads what a model wrote back, strictly.

Looking for an answer inside other text would hide how often a model ignores the format
it was given, and would make two models hard to compare.
"""

import re

from pydantic_core import from_json

_WHOLE_FENCED_BLOCK = re.compile(r"```\w*\s*\n(.*)\n\s*```", re.DOTALL)


def object_in(completion: str) -> dict[str, object]:
    """The one JSON object that is all of the completion, or all of a fenced block."""
    text = completion.strip()
    fenced = _WHOLE_FENCED_BLOCK.fullmatch(text)
    try:
        document = from_json(fenced[1] if fenced else text, allow_inf_nan=False)
    except ValueError as error:
        raise ValueError(f"not one JSON object: {error}") from error
    if not isinstance(document, dict):
        raise ValueError("not one JSON object: the JSON is something else")
    return document


def object_or_text(completion: str) -> object:
    try:
        return object_in(completion)
    except ValueError:
        # Kept as text, which the reader of a file turns into "no answer" and why.
        return completion
