"""The commands of Suite B, in which someone calls in sick and has to be replaced."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from shiftproof.case_set import Suite, case_files
from shiftproof.command_io import (
    OutputFormat,
    fingerprint_to_ask_about,
    needing_inspect,
    prices_from,
    read_input,
    refuse,
    require_same_set,
    require_unused,
    write,
    write_manifest,
)
from shiftproof.compare_command import print_comparison, require_one_set
from shiftproof.cover.answers import CoverPredictions, first_answers, read_decisions
from shiftproof.cover.build import CoverCase, build_covers
from shiftproof.cover.compare import compare_cover_methods
from shiftproof.cover.key import CoverKeyEntry, read_cover_key
from shiftproof.cover.score import CoverScore
from shiftproof.cover.situation import Situation
from shiftproof.cover.summary import score_covers, scored_covers
from shiftproof.cover_report import (
    render_cover_comparison,
    render_cover_key,
    render_cover_scores,
    render_situation,
    summarise_covers,
)
from shiftproof.report_lines import render_as_json
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.sides import sides_of

cover_app = typer.Typer(help="Find lawful cover for the shift of a sick employee.")

_SCORE_RENDERERS = {
    OutputFormat.TEXT: render_cover_scores,
    OutputFormat.JSON: render_as_json,
}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_cover_comparison,
    OutputFormat.JSON: render_as_json,
}


def _write_covers(cases: Sequence[CoverCase], directory: Path) -> None:
    shown = directory / "cases"
    shown.mkdir(parents=True)
    for case in cases:
        write(render_situation(case.situation), shown / f"{case.key.id}.json")
    write(render_cover_key(cases), directory / "key.json")


@cover_app.command("build")
def build(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each kind. A copy has 4 cases.")
    ],
    out: Annotated[Path, typer.Option(help="Directory to write, new or empty.")],
) -> None:
    """Write sick calls with a known answer, and the answers in a file apart from them.

    Show an agent only what is in cases/. Exits 2 if the directory is in use.
    """
    try:
        require_unused(out)
        cases = build_covers(seed, copies)
        _write_covers(cases, out)
        write_manifest(out / "cases", Suite.B, seed, copies)
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_covers(cases), nl=False)


@cover_app.command("score")
def score(
    key_file: Annotated[Path, typer.Argument(metavar="KEY")],
    answers_file: Annotated[Path, typer.Argument(metavar="ANSWERS")],
    output_format: Annotated[
        OutputFormat, typer.Option("--format")
    ] = OutputFormat.TEXT,
    price_in: Annotated[
        float | None, typer.Option(min=0, help="Your price for a million input tokens.")
    ] = None,
    price_out: Annotated[
        float | None, typer.Option(min=0, help="The same for output tokens.")
    ] = None,
) -> None:
    """Compare an agent's decisions with the key of a set of sick calls.

    Exits 0 however poor the score is, and 2 if a file cannot be read or used.
    """
    prices = prices_from(price_in, price_out)
    key = read_input(key_file, read_cover_key)
    predictions = read_input(answers_file, read_decisions)
    if prices and not predictions.tokens:
        refuse(f"{answers_file} has no token counts to price")
    require_same_set(predictions.meta, key_file)
    report = score_covers(key, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


def _with_first_answers(file: Path, final: CoverPredictions) -> CoverPredictions:
    if final.attempts is None:
        refuse(f"{file} does not say what the first attempts were")
    return final._replace(runs=first_answers(final.attempts))


@cover_app.command("compare")
def compare_runs(
    key_file: Annotated[Path, typer.Argument(metavar="KEY")],
    a_file: Annotated[Path, typer.Argument(metavar="A")],
    b_file: Annotated[Path, typer.Argument(metavar="B")],
    first_attempt: Annotated[
        bool, typer.Option("--first-attempt", help="Compare what was answered first.")
    ] = False,
    fail_if_worse: Annotated[
        bool, typer.Option("--fail-if-worse", help="Exit 1 if A is better.")
    ] = False,
) -> None:
    """Compare two answers files for the same set, case by case.

    Takes the final attempt at each case. A is the earlier run and B the new one. Exits
    0 whatever the verdict is, unless --fail-if-worse is given, and 2 if the files
    cannot be compared.
    """
    key = read_input(key_file, read_cover_key)
    a, b = (read_input(file, read_decisions) for file in (a_file, b_file))
    require_one_set(key_file, (a_file, a.meta), (b_file, b.meta))
    if first_attempt:
        a, b = _with_first_answers(a_file, a), _with_first_answers(b_file, b)
    level = "the first attempt" if first_attempt else "the final attempt"
    sides = sides_of(key, a, b, scored_covers, CoverScore.passes)
    print_comparison(sides, level, fail_if_worse)


def _read_situations(directory: Path) -> list[Situation]:
    files = case_files(directory / "cases")
    return [read_input(path, Situation.model_validate_json) for path in files]


def _read_key_of(
    directory: Path, situations: Sequence[Situation]
) -> tuple[CoverKeyEntry, ...]:
    key = read_input(directory / "key.json", read_cover_key)
    if sorted(each.rota.id for each in situations) != sorted(each.id for each in key):
        refuse(f"the cases in {directory} are not the ones in its key")
    return key


@cover_app.command("baselines")
def show_baselines(
    directory: Annotated[Path, typer.Argument(metavar="DIR")],
    output_format: Annotated[
        OutputFormat, typer.Option("--format")
    ] = OutputFormat.TEXT,
) -> None:
    """Score methods that need no model on a set written by the build command.

    Exits 2 if the set cannot be read or its cases do not match its key.
    """
    situations = _read_situations(directory)
    key = _read_key_of(directory, situations)
    comparison = compare_cover_methods(key, situations)
    typer.echo(_COMPARISON_RENDERERS[output_format](comparison), nl=False)


def _read_situations_to_ask(directory: Path) -> list[Situation]:
    situations = _read_situations(directory)
    if not situations:
        refuse(f"there are no cases in {directory / 'cases'}")
    return situations


# Typer reads the options from the parameters, so seven options need seven of them.
@cover_app.command("run")
def run_model(  # noqa: PLR0913
    directory: Annotated[Path, typer.Argument(metavar="CASES_DIR")],
    *,
    model: Annotated[
        str, typer.Option(help="Goes to Inspect AI as it is, for example openai/NAME.")
    ],
    out: Annotated[Path, typer.Option(help="Directory to write, new or empty.")],
    epochs: Annotated[
        int, typer.Option(min=1, help="How often to ask about each sick call.")
    ] = 1,
    rules: Annotated[
        RulesMode, typer.Option(help="Give the rules with their numbers, or by name.")
    ] = RulesMode.GIVEN,
    attempts: Annotated[
        int, typer.Option(min=1, help="The most answers to a case. 1 allows no repair.")
    ] = 3,
    limit: Annotated[
        int | None, typer.Option(min=1, help="Ask about the first cases only.")
    ] = None,
) -> None:
    """Ask a model to cover the sick calls of a set, and score its answers.

    An answer that fails the checks is sent back with what they found. Exits 0 however
    poor the score is, and 2 if there are no answers to score.
    """
    with needing_inspect():
        from shiftproof.runner.cover_export import export_cover_log
        from shiftproof.runner.cover_task import suite_b
        from shiftproof.runner.run import add_scores, write_answers
        from shiftproof.runner.scorer import lawful_cover

        require_unused(out)
        situations = _read_situations_to_ask(directory)
        fingerprint = fingerprint_to_ask_about(directory / "cases")
        task = suite_b(situations, rules, attempts, fingerprint, limit)
        log = write_answers(task, model, epochs, out, export_cover_log)
        # Read only now, after the model has answered.
        key = _read_key_of(directory, situations)
        add_scores(log, lawful_cover(key))
    predictions = read_input(out / "answers.json", read_decisions)
    typer.echo(render_cover_scores(score_covers(key, predictions)), nl=False)


@cover_app.command("export")
def export_answers(
    log_file: Annotated[Path, typer.Argument(metavar="LOG")],
    *,
    out: Annotated[Path, typer.Option(help="File to write.")],
) -> None:
    """Write the answers in the log of an earlier run to a file that score can read.

    Exits 2 if the run did not finish or the log is not one of ours.
    """
    with needing_inspect():
        from shiftproof.runner.cover_export import export_cover_log
        from shiftproof.runner.export import render_answers

        write(render_answers(export_cover_log(log_file)), out)
