"""Arguments and options that the commands of more than one suite have."""

from pathlib import Path
from typing import Annotated

import typer

from shiftproof.command_io import OutputFormat
from shiftproof.scoring.answers import RulesMode

KeyFile = Annotated[Path, typer.Argument(metavar="KEY")]
AnswersFile = Annotated[Path, typer.Argument(metavar="ANSWERS")]
Format = Annotated[OutputFormat, typer.Option("--format")]
PriceIn = Annotated[
    float | None, typer.Option(min=0, help="Your price for a million input tokens.")
]
PriceOut = Annotated[
    float | None, typer.Option(min=0, help="The same for output tokens.")
]

EarlierAnswers = Annotated[Path, typer.Argument(metavar="A")]
NewAnswers = Annotated[Path, typer.Argument(metavar="B")]
FirstAttempt = Annotated[
    bool, typer.Option("--first-attempt", help="Compare what was answered first.")
]
FailIfWorse = Annotated[
    bool, typer.Option("--fail-if-worse", help="Exit 1 if A is better.")
]

ModelName = Annotated[
    str, typer.Option(help="Goes to Inspect AI as it is, for example openai/NAME.")
]
NewDirectory = Annotated[Path, typer.Option(help="Directory to write, new or empty.")]
Rules = Annotated[
    RulesMode, typer.Option(help="Give the rules with their numbers, or by name.")
]
MostAttempts = Annotated[
    int, typer.Option(min=1, help="The most answers to a case. 1 allows no repair.")
]

LogFile = Annotated[Path, typer.Argument(metavar="LOG")]
NewFile = Annotated[Path, typer.Option(help="File to write.")]
