"""The commands of Suite C, in which a week of open slots gets its employees."""

from collections.abc import Sequence
from pathlib import Path
from typing import Annotated

import typer

from shiftproof.case_set import MANIFEST, Suite, case_files
from shiftproof.command_io import (
    OutputFormat,
    needing_inspect,
    prices_from,
    read_input,
    refuse,
    require_same_set,
    require_token_counts,
    require_unused,
    settings_for,
    verified_fingerprint,
    write,
    write_manifest,
)
from shiftproof.command_options import (
    AnswersDirectory,
    AnswersFile,
    AssumedAnswer,
    AssumedFeedback,
    DryRun,
    DryRunOptions,
    EarlierAnswers,
    FailIfWorse,
    FirstAttempt,
    FirstCases,
    Format,
    KeyFile,
    LogFile,
    MaxConnections,
    MaxTokens,
    ModelName,
    MostAttempts,
    NewAnswers,
    NewDirectory,
    NewFile,
    PriceIn,
    PriceOut,
    ReasoningEffort,
    Rules,
    RunOptions,
    RunPriceIn,
    RunPriceOut,
    SamplingSeed,
    Temperature,
)
from shiftproof.compare_command import (
    level_of,
    print_comparison,
    read_attempts_to_compare,
)
from shiftproof.dry_run_command import (
    FirstMessages,
    directory_for_answers,
    print_dry_run,
)
from shiftproof.report_lines import render_as_json
from shiftproof.roster.answers import read_roster, read_rosters
from shiftproof.roster.brief import Brief
from shiftproof.roster.build import build_rosters
from shiftproof.roster.compare import compare_roster_methods
from shiftproof.roster.key import RosterCase, RosterKeyEntry, read_roster_key
from shiftproof.roster.score import RosterScore
from shiftproof.roster.summary import score_rosters, scored_rosters
from shiftproof.roster_report import (
    render_roster_comparison,
    render_roster_scores,
    summarise_rosters,
)
from shiftproof.runner.roster_prompt import PROMPT_VERSION, task_text
from shiftproof.scoring.answers import RulesMode
from shiftproof.scoring.matching import first_by_id
from shiftproof.scoring.sides import sides_of
from shiftproof.set_files import write_roster_files

roster_app = typer.Typer(help="Fill the open slots of a week lawfully.")

_SCORE_RENDERERS = {
    OutputFormat.TEXT: render_roster_scores,
    OutputFormat.JSON: render_as_json,
}
_COMPARISON_RENDERERS = {
    OutputFormat.TEXT: render_roster_comparison,
    OutputFormat.JSON: render_as_json,
}


@roster_app.command("build")
def build(
    *,
    seed: Annotated[
        int, typer.Option(min=0, help="The same seed gives the same cases.")
    ],
    copies: Annotated[
        int, typer.Option(min=1, help="How many of each band. A copy has 3 cases.")
    ],
    out: NewDirectory,
) -> None:
    """Write weeks of open slots, and one lawful answer to each in a file apart.

    Show an agent only what is in cases/. Exits 2 if the directory is in use.
    """
    try:
        require_unused(out)
        cases = build_rosters(seed, copies)
        shown = write_roster_files(cases, out)
        write_manifest(shown, Suite.C, seed, copies)
    except OSError as error:
        refuse(f"cannot write {out}: {error.strerror}")
    typer.echo(summarise_rosters(cases), nl=False)


def _sizes_in(briefs: Sequence[Brief]) -> list[tuple[str, int, int]]:
    return sorted((each.id, len(each.employees), len(each.slots)) for each in briefs)


def _sizes_said(key: Sequence[RosterKeyEntry]) -> list[tuple[str, int, int]]:
    return sorted((entry.id, entry.employees, entry.slots) for entry in key)


def _read_briefs(directory: Path) -> list[Brief]:
    files = case_files(directory / "cases")
    return [read_input(path, Brief.model_validate_json) for path in files]


def _with_key(key_file: Path, briefs: Sequence[Brief]) -> list[RosterCase]:
    key = read_input(key_file, read_roster_key)
    if _sizes_in(briefs) != _sizes_said(key):
        refuse(f"the cases in {key_file.parent} are not the ones in its key")
    by_id = {brief.id: brief for brief in briefs}
    return [RosterCase(by_id[entry.id], entry) for entry in key]


def _read_cases(key_file: Path) -> list[RosterCase]:
    """The key has no times and no ages, so the briefs next to it are needed too."""
    return _with_key(key_file, _read_briefs(key_file.parent))


def _require_unchanged_cases(key_file: Path) -> None:
    if key_file.with_name(MANIFEST).exists():
        verified_fingerprint(key_file.with_name("cases"))


@roster_app.command("score")
def score(
    key_file: KeyFile,
    answers_file: AnswersFile,
    output_format: Format = OutputFormat.TEXT,
    price_in: PriceIn = None,
    price_out: PriceOut = None,
) -> None:
    """Judge an agent's rosters with the checker, and count the slots they fill.

    Reads the cases next to the key. Exits 0 however poor the score is, and 2 if a file
    cannot be read or used.
    """
    prices = prices_from(price_in, price_out)
    cases = _read_cases(key_file)
    predictions = read_input(answers_file, read_rosters)
    require_token_counts(answers_file, predictions.tokens, prices)
    require_same_set(predictions.meta, key_file)
    _require_unchanged_cases(key_file)
    report = score_rosters(cases, predictions, prices)
    typer.echo(_SCORE_RENDERERS[output_format](report), nl=False)


@roster_app.command("compare")
def compare_runs(
    key_file: KeyFile,
    a_file: EarlierAnswers,
    b_file: NewAnswers,
    first_attempt: FirstAttempt = False,
    fail_if_worse: FailIfWorse = False,
) -> None:
    """Compare two answers files for the same set, case by case.

    Takes the final attempt at each case, and reads the cases next to the key. A is the
    earlier run and B the new one. Exits 0 whatever the verdict is, unless
    --fail-if-worse is given, and 2 if the files cannot be compared.
    """
    cases = _read_cases(key_file)
    a, b = read_attempts_to_compare(
        key_file, (a_file, b_file), read_roster, first_attempt
    )
    _require_unchanged_cases(key_file)
    sides = sides_of(cases, a, b, scored_rosters, RosterScore.passes)
    print_comparison(sides, level_of(first_attempt), fail_if_worse)


@roster_app.command("baselines")
def show_baselines(
    directory: Annotated[Path, typer.Argument(metavar="DIR")],
    output_format: Format = OutputFormat.TEXT,
) -> None:
    """Score methods that need no model on a set written by the build command.

    Exits 2 if the set cannot be read or its cases do not match its key.
    """
    comparison = compare_roster_methods(_read_cases(directory / "key.json"))
    typer.echo(_COMPARISON_RENDERERS[output_format](comparison), nl=False)


def _read_briefs_to_ask(directory: Path) -> list[Brief]:
    briefs = _read_briefs(directory)
    if not briefs:
        refuse(f"there are no cases in {directory / 'cases'}")
    return briefs


def _first_messages(directory: Path, options: RunOptions) -> FirstMessages:
    briefs = _read_briefs_to_ask(directory)
    verified_fingerprint(directory / "cases")
    asked = first_by_id(briefs, options.limit)
    texts = [task_text(brief, options.rules) for brief in asked]
    return FirstMessages(Suite.C, PROMPT_VERSION, texts)


def _ask(directory: Path, out: Path, options: RunOptions, attempts: int) -> None:
    with needing_inspect():
        from shiftproof.runner.roster_task import export_roster_log, suite_c
        from shiftproof.runner.run import add_scores, with_settings, write_answers
        from shiftproof.runner.scorer import lawful_roster

        require_unused(out)
        briefs = _read_briefs_to_ask(directory)
        fingerprint = verified_fingerprint(directory / "cases")
        task = suite_c(briefs, options.rules, attempts, fingerprint, options.limit)
        task = with_settings(task, options.settings, options.max_connections)
        log = write_answers(task, options.model, options.epochs, out, export_roster_log)
        # Read only now, after the model has answered.
        cases = _with_key(directory / "key.json", briefs)
        add_scores(log, lawful_roster(cases))
    predictions = read_input(out / "answers.json", read_rosters)
    typer.echo(render_roster_scores(score_rosters(cases, predictions)), nl=False)


# One parameter for each option again, as in cover run.
@roster_app.command("run")
def run_model(  # noqa: PLR0913
    directory: Annotated[Path, typer.Argument(metavar="SET_DIR")],
    *,
    model: ModelName,
    out: AnswersDirectory = None,
    epochs: Annotated[
        int, typer.Option(min=1, help="How often to ask about each week.")
    ] = 1,
    rules: Rules = RulesMode.GIVEN,
    attempts: MostAttempts = 3,
    limit: FirstCases = None,
    max_tokens: MaxTokens = None,
    reasoning_effort: ReasoningEffort = None,
    temperature: Temperature = None,
    sampling_seed: SamplingSeed = None,
    max_connections: MaxConnections = None,
    dry_run: DryRun = False,
    price_in: RunPriceIn = None,
    price_out: RunPriceOut = None,
    assume_answer_tokens: AssumedAnswer = None,
    assume_feedback_tokens: AssumedFeedback = None,
) -> None:
    """Ask a model to fill the weeks of a set, and score its answers.

    An answer that fails is sent back with what is wrong with it. Exits 0 however poor
    the score is, and 2 if there are no answers to score.
    """
    settings = settings_for(
        epochs, max_tokens, reasoning_effort, temperature, sampling_seed
    )
    options = RunOptions(model, epochs, rules, limit, settings, max_connections)
    for_dry_run = DryRunOptions(
        price_in, price_out, assume_answer_tokens, assume_feedback_tokens
    )
    if dry_run:
        messages = _first_messages(directory, options)
        print_dry_run(messages, options, for_dry_run, attempts)
        return
    _ask(directory, directory_for_answers(out, for_dry_run), options, attempts)


@roster_app.command("export")
def export_answers(log_file: LogFile, *, out: NewFile) -> None:
    """Write the answers in the log of an earlier run to a file that score can read.

    Exits 2 if the run did not finish or the log is not one of ours.
    """
    with needing_inspect():
        from shiftproof.runner.export import render_answers
        from shiftproof.runner.roster_task import export_roster_log

        write(render_answers(export_roster_log(log_file)), out)
