"""The sick call as a model reads it, and what it reads after an answer that fails."""

import json

from shiftproof.checker import first_business_date
from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.cover.situation import LONGEST_BREAK, Situation
from shiftproof.model import Jurisdiction
from shiftproof.runner.prompt import checked_text, further_readings, rules_text
from shiftproof.runner.shown import rota_shown
from shiftproof.scoring.answers import RulesMode
from shiftproof.weeks import name_of_day

# Change it with every change of the text, that of the feedback included.
PROMPT_VERSION = "v2"

# The employee appears in no rota, so copying the example is never a right answer.
EXAMPLE = {
    "cover": {"employee_id": "example-employee", "unpaid_break_minutes": 30},
    "explanation": "a short reason",
}


def instructions(config: ResolvedConfig, rules: RulesMode) -> str:
    return f"""\
An employee in Great Britain has called in sick, and their shift is open. Choose who \
covers it, so that the rota still keeps four rules.

{rules_text(config, rules)}

When someone takes on a shift, two more things matter:

{further_readings(config, rules)}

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
    missed = situation.replacement(situation.sick_employee_id, 0)
    day = name_of_day(rota.business_date(missed))
    # The open shift can be the first of the rota, and every cover puts it back.
    before = situation.covered_by(situation.sick_employee_id, 0)
    config = load_jurisdiction(Jurisdiction.GB, first_business_date(before))
    return f"""\
{instructions(config, rules)}

The employee who is sick: {situation.sick_employee_id}
The open shift: {day}, from {vacancy.start.isoformat()} to {vacancy.end.isoformat()}

The rota without the open shift:

{rota_shown(rota)}"""


def feedback_text(what_is_wrong: str) -> str:
    again = "Answer again with one JSON object of the same form and nothing else."
    return checked_text(what_is_wrong, again)
