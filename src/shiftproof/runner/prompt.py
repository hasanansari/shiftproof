"""The task as a model reads it, with every number taken from the configuration."""

import json
from collections.abc import Callable, Mapping
from datetime import timedelta

from shiftproof.checker import first_business_date
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.config.schema import BreakTier, RestOption
from shiftproof.model import Jurisdiction, Rota
from shiftproof.report import render_by_line
from shiftproof.rules.daily_rest import WINDOW_LENGTH
from shiftproof.scoring.answers import RulesMode
from shiftproof.wording import counted

# Change it with every change of the text, or runs of two texts would look alike.
PROMPT_VERSION = "v1"

LAW = "the Working Time Regulations 1998"
NAMES = {
    "daily_rest": "daily rest",
    "breaks": "rest breaks during a shift",
    "weekly_rest": "weekly rest",
    "young_hours": "the maximum working time of a young worker",
}
DATES = {
    "daily_rest": "the date of the shift before the rest that is too short",
    "breaks": "the date of the shift",
    "weekly_rest": "the Monday of the week",
    "young_hours": "the date of the shift if a day is too long, "
    "the Monday of the week if a week is too long",
}
# The employee and the date appear in no rota, so copying them is never a right answer.
EXAMPLE = {
    "claims": [
        {
            "rule_id": "breaks",
            "employee_id": "example-employee",
            "business_date": "1900-01-01",
            "explanation": "a short reason",
        }
    ]
}


def _duration(minutes: int) -> str:
    hours, rest = divmod(minutes, 60)
    parts = (
        counted(hours, "hour", "hours") if hours else "",
        counted(rest, "minute", "minutes") if rest else "",
    )
    return " ".join(filter(None, parts))


def _breaks_needed(tiers: tuple[BreakTier, ...]) -> str:
    return " and ".join(
        f"at least {_duration(tier.break_minutes)} if the working time is more than "
        f"{_duration(tier.working_time_over_minutes)}"
        for tier in tiers
    )


def _weekly_hours(options: tuple[RestOption, ...]) -> int:
    # The longer periods are only for employees with fortnightly rest (A18).
    return min(options, key=lambda option: option.period_days).rest_hours


def _requirements(config: ResolvedConfig) -> dict[str, str]:
    daily, breaks = config.daily_rest.parameters, config.breaks.parameters
    weekly, young = config.weekly_rest.parameters, config.young_worker_hours.parameters
    return {
        "daily_rest": "between the end of a shift and the start of the employee's next "
        f"shift, an adult has at least {daily.adult_min_hours} hours of rest and a "
        f"young worker at least {daily.young_min_hours} hours.",
        "breaks": "the unpaid break of an adult's shift is "
        f"{_breaks_needed(breaks.adult)}. For a young worker's shift it is "
        f"{_breaks_needed(breaks.young)}.",
        "weekly_rest": "in every week an adult has one unbroken rest of at least "
        f"{_weekly_hours(weekly.adult)} hours and a young worker one of at least "
        f"{_weekly_hours(weekly.young)} hours.",
        "young_hours": "the working time of a young worker is at most "
        f"{young.max_hours_per_day} hours a day and "
        f"{young.max_hours_per_week} hours a week.",
    }


def _readings(config: ResolvedConfig) -> tuple[str, ...]:
    adult = config.young_worker_under_age.parameters.age
    return (
        f"An adult is {adult} or over on the date of the shift. A young worker is "
        f"under {adult}.",
        "Working time is the length of a shift minus its unpaid break.",
        "A week runs from Monday to Sunday, from midnight to midnight.",
        "A rest that runs over the end of a week counts in full for both weeks.",
        "The rota lists everything that is scheduled in its period, and no work "
        "happens outside it. For weekly rest, only time inside the period counts.",
        "Exactly at a limit is lawful. One minute less rest or break than required, "
        "or one minute more work than allowed, is not.",
    )


def _bullets(lines: Mapping[str, str]) -> str:
    return "\n".join(f"- {rule_id}: {text}" for rule_id, text in lines.items())


def _given(config: ResolvedConfig) -> str:
    readings = "\n".join(f"- {reading}" for reading in _readings(config))
    return f"""\
These are the rules, from {LAW}:

{_bullets(_requirements(config))}

Read them and the rota like this:

{readings}"""


def _unspecified(_: ResolvedConfig) -> str:
    return f"""\
These are the rules, all from {LAW}:

{_bullets(NAMES)}"""


_RULES: Mapping[RulesMode, Callable[[ResolvedConfig], str]] = {
    RulesMode.GIVEN: _given,
    RulesMode.UNSPECIFIED: _unspecified,
}


def rules_text(config: ResolvedConfig, rules: RulesMode) -> str:
    """The part that every suite has, so that no two of them state other rules."""
    return _RULES[rules](config)


def _further_given(config: ResolvedConfig) -> str:
    window = WINDOW_LENGTH // timedelta(hours=1)
    daily = config.daily_rest.parameters.adult_min_hours
    weekly = _weekly_hours(config.weekly_rest.parameters.adult)
    return f"""\
- An employee can work two shifts on one day. For such a day, daily rest is one \
unbroken rest of the required length in the {window} hours from the start of each \
shift. The working time of both shifts is added up, and the time between them counts \
as a break.
- An adult's weekly rest comes on top of daily rest, so it is at least \
{weekly + daily} hours."""


def _further_unspecified(_: ResolvedConfig) -> str:
    return """\
- An employee can work two shifts on one day if the rules are still met.
- An adult's weekly rest comes on top of daily rest."""


_FURTHER_READINGS: Mapping[RulesMode, Callable[[ResolvedConfig], str]] = {
    RulesMode.GIVEN: _further_given,
    RulesMode.UNSPECIFIED: _further_unspecified,
}


def further_readings(config: ResolvedConfig, rules: RulesMode) -> str:
    """For the suites in which an answer adds shifts to the rota.

    Nobody in Suite A works twice in a day or has a weekly rest that is open to doubt,
    so the text that every suite has does not mention either (decision 152).
    """
    return _FURTHER_READINGS[rules](config)


def checked_text(what_is_wrong: str, again: str) -> str:
    """What a model reads after an answer that fails."""
    return f"""\
Your answer was checked. This is the result:

{what_is_wrong}
{again}"""


def instructions(config: ResolvedConfig, rules: RulesMode) -> str:
    return f"""\
You check a rota of workers in Great Britain against four rules. Find every breach of \
them.

{rules_text(config, rules)}

Report each breach once, with the id of the rule, the id of the employee and one date:

{_bullets(DATES)}

The date of a shift is the local date on which it starts, even if it ends a day later.

Reply with one JSON object of this form:

{json.dumps(EXAMPLE)}

The employee and the date in it are made up. The explanation is optional. If the rota \
is lawful, the list is empty: {json.dumps({"claims": []})}

Reply with the object and nothing else."""


def task_text(rota: Rota, rules: RulesMode) -> str:
    config = load_jurisdiction(Jurisdiction.GB, first_business_date(rota))
    return f"{instructions(config, rules)}\n\nThe rota:\n\n{render_by_line(rota)}"
