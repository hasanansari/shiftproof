"""Every command that a document shows exists and has the options it is given there.

Nothing is run here. Other tests hold the outputs in the README against the commands.
"""

import re
from itertools import takewhile
from pathlib import Path

import pytest
from typer.core import TyperGroup
from typer.main import get_command

from shiftproof.cli import app
from tests.documents import DOCUMENTS, ROOT, name_of

# The lines of a shell block, and code inside a sentence.
CODE = re.compile(r"^```sh\n(.*?)^```$|`([^`\n]+)`", re.MULTILINE | re.DOTALL)
OPTION = re.compile(r"--[a-z-]+")


def commands_in(document: str) -> list[str]:
    code = "\n".join(block or span for block, span in CODE.findall(document))
    return re.findall(r"(?<!\S)shiftproof (.+)", code)


def options_of(shown: str) -> set[str]:
    """What the command takes. A name that no command has is a KeyError."""
    command = get_command(app)
    for word in takewhile(lambda word: not word.startswith("-"), shown.split()):
        if not isinstance(command, TyperGroup):
            break
        command = command.commands[word]
    return {"--help", *(name for each in command.params for name in each.opts)}


@pytest.mark.parametrize("document", DOCUMENTS, ids=name_of)
def test_every_command_exists_and_has_the_options_it_is_given(document: Path) -> None:
    for shown in commands_in(document.read_text(encoding="utf-8")):
        assert {*OPTION.findall(shown)} <= options_of(shown), shown


def test_commands_are_found_in_blocks_and_in_sentences() -> None:
    readme = commands_in((ROOT / "README.md").read_text(encoding="utf-8"))
    assert "baselines suite" in readme
    assert "roster score" in readme


def test_a_wrong_option_and_a_wrong_command_are_noticed() -> None:
    (shown,) = commands_in("```sh\nuv run shiftproof cover build --copy 3\n```\n")
    assert not {*OPTION.findall(shown)} <= options_of(shown)
    with pytest.raises(KeyError, match="bild"):
        options_of("cover bild --copies 3")
