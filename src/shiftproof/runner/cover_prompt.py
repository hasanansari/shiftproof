"""The sick call as a model reads it, and what it reads after an answer that fails."""

import json
from collections.abc import Callable, Mapping
from datetime import timedelta

from shiftproof.checker import first_business_date
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.cover.situation import LONGEST_BREAK, Situation
from shiftproof.model import Jurisdiction
from shiftproof.report import render_rota_by_line
from shiftproof.rules.daily_rest import WINDOW_LENGTH
from shiftproof.runner.prompt import rules_text, weekly_hours
from shiftproof.scoring.answers import RulesMode

# Change it with every change of the text, that of the feedback included.
PROMPT_VERSION = "v1"

# The employee appears in no rota, so copying the example is never a right answer.
EXAMPLE = {
    "cover": {"employee_id": "example-employee", "unpaid_break_minutes": 30},
    "explanation": "a short reason",
}


def _given(config: ResolvedConfig) -> str:
    window = WINDOW_LENGTH // timedelta(hours=1)
    daily = config.daily_rest.parameters.adult_min_hours
    weekly = weekly_hours(config.weekly_rest.parameters.adult)
    return f"""\
- An employee can work two shifts on one day. For such a day, daily rest is one \
unbroken rest of the required length in the {window} hours from the start of each \
shift. The working time of both shifts is added up, and the time between them counts \
as a break.
- An adult's weekly rest comes on top of daily rest, so it is at least \
{weekly + daily} hours."""


def _unspecified(_: ResolvedConfig) -> str:
    return """\
- An employee can work two shifts on one day if the rules are still met.
- An adult's weekly rest comes on top of daily rest."""


# Nobody in Suite A works twice in a day or has a weekly rest that is open to doubt, so
# the text that both suites share does not mention either (decision 152).
_FURTHER_READINGS: Mapping[RulesMode, Callable[[ResolvedConfig], str]] = {
    RulesMode.GIVEN: _given,
    RulesMode.UNSPECIFIED: _unspecified,
}


def instructions(config: ResolvedConfig, rules: RulesMode) -> str:
    return f"""\
An employee in Great Britain has called in sick, and their shift is open. Choose who \
covers it, so that the rota still keeps four rules.

{rules_text(config, rules)}

When someone takes on a shift, two more things matter:

{_FURTHER_READINGS[rules](config)}

The cover has the start and the end of the open shift, and no other shift changes. \
Choose one employee from the rota, but not the one who is sick, and an unpaid break of \
0 to {LONGEST_BREAK} minutes for them. The rota with this cover must keep all of the \
rules.

Reply with one JSON object of this form:

{json.dumps(EXAMPLE)}

The employee and the break in it are made up. The explanation is optional. If nobody \
can lawfully cover the shift, the answer is: {json.dumps({"cover": None})}

Reply with the object and nothing else."""


def task_text(situation: Situation, rules: RulesMode) -> str:
    rota, vacancy = situation.rota, situation.vacancy
    # The open shift can be the first of the rota, and every cover puts it back.
    before = situation.covered_by(situation.sick_employee_id, 0)
    config = load_jurisdiction(Jurisdiction.GB, first_business_date(before))
    return f"""\
{instructions(config, rules)}

The employee who is sick: {situation.sick_employee_id}
The open shift: from {vacancy.start.isoformat()} to {vacancy.end.isoformat()}

The rota without the open shift:

{render_rota_by_line(rota)}"""


def feedback_text(what_is_wrong: str) -> str:
    return f"""\
Your answer was checked. This is the result:

{what_is_wrong}
Answer again with one JSON object of the same form and nothing else."""
