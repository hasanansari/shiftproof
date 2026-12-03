"""Arguments and options that the commands of more than one suite have."""

from pathlib import Path
from typing import Annotated, NamedTuple

import typer

from shiftproof.command_io import OutputFormat
from shiftproof.dry_run.forecast import Guesses
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.settings import Effort, Settings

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
FirstCases = Annotated[
    int | None, typer.Option(min=1, help="Ask about the first cases only.")
]
MaxTokens = Annotated[
    int | None, typer.Option(min=1, help="End each answer after this many tokens.")
]
ReasoningEffort = Annotated[
    Effort | None, typer.Option(help="How much to reason before an answer.")
]
Temperature = Annotated[
    float | None,
    typer.Option(min=0, max=2, help="Of the sampling. 0 is the least random."),
]
SamplingSeed = Annotated[
    int | None, typer.Option(min=0, help="Seed of the sampling, for one epoch.")
]
MaxConnections = Annotated[
    int | None, typer.Option(min=1, help="The most requests to have open at once.")
]

AnswersDirectory = Annotated[
    Path | None,
    typer.Option(help="Directory to write, new or empty. Not needed for --dry-run."),
]
_FOR_A_DRY_RUN = "Only with --dry-run"
DryRun = Annotated[
    bool,
    typer.Option("--dry-run", help="Say how large the run would be, and ask nobody."),
]
AssumedAnswer = Annotated[
    int | None,
    typer.Option(
        "--assume-answer-tokens",
        min=1,
        show_default=str(Guesses().answer),
        help="A guess at the length of an answer.",
        rich_help_panel=_FOR_A_DRY_RUN,
    ),
]
AssumedFeedback = Annotated[
    int | None,
    typer.Option(
        "--assume-feedback-tokens",
        min=1,
        show_default=str(Guesses().feedback),
        help="The same for what is sent back after an answer that fails.",
        rich_help_panel=_FOR_A_DRY_RUN,
    ),
]
RunPriceIn = Annotated[
    float | None,
    typer.Option(
        "--price-in",
        min=0,
        help="Your price for a million input tokens.",
        rich_help_panel=_FOR_A_DRY_RUN,
    ),
]
RunPriceOut = Annotated[
    float | None,
    typer.Option(
        "--price-out",
        min=0,
        help="The same for output tokens.",
        rich_help_panel=_FOR_A_DRY_RUN,
    ),
]

LogFile = Annotated[Path, typer.Argument(metavar="LOG")]
NewFile = Annotated[Path, typer.Option(help="File to write.")]


class RunOptions(NamedTuple):
    """What a run asks, however it is asked."""

    model: str
    epochs: int
    rules: RulesMode
    limit: int | None
    settings: Settings
    max_connections: int | None


class DryRunOptions(NamedTuple):
    """What only a dry run has a use for."""

    price_in: float | None
    price_out: float | None
    answer_tokens: int | None
    feedback_tokens: int | None = None
