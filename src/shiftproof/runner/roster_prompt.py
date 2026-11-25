"""The open week as a model reads it, and what it reads after an answer that fails."""

import json

from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.cover.situation import LONGEST_BREAK
from shiftproof.model import Jurisdiction
from shiftproof.report import render_by_line
from shiftproof.roster.brief import Brief
from shiftproof.runner.prompt import checked_text, further_readings, rules_text
from shiftproof.scoring.answers import RulesMode

# Change it with every change of the text, that of the feedback included.
PROMPT_VERSION = "v1"

# No brief has this slot or this employee, so copying them is never a right answer.
EXAMPLE = {
    "assignments": [
        {
            "slot": "example-slot",
            "employee_id": "example-employee",
            "unpaid_break_minutes": 30,
        }
    ],
    "explanation": "a short reason",
}


def instructions(config: ResolvedConfig, rules: RulesMode) -> str:
    return f"""\
A week of work in Great Britain is divided into slots, and nobody has been given any \
of them yet. Choose who works each slot, so that the rota this makes keeps four rules.

{rules_text(config, rules)}

When you give out the slots, two more things matter:

{further_readings(config, rules)}

Give every slot to one employee, with an unpaid break of 0 to {LONGEST_BREAK} minutes. \
The slot becomes a shift of that employee, with exactly the start and the end that it \
has below. No employee may have two slots that overlap. The rota with all of these \
shifts must keep all of the rules. A lawful assignment of every slot exists.

Reply with one JSON object of this form:

{json.dumps(EXAMPLE)}

The slot, the employee and the break in it are made up. The list needs one entry for \
every slot. The explanation is optional.

Reply with the object and nothing else."""


def task_text(brief: Brief, rules: RulesMode) -> str:
    config = load_jurisdiction(Jurisdiction.GB, brief.first_date())
    return f"""\
{instructions(config, rules)}

The week, the employees and the slots:

{render_by_line(brief)}"""


def feedback_text(what_is_wrong: str) -> str:
    again = (
        "Answer again with one JSON object of the same form, with an entry for every "
        "slot, and nothing else."
    )
    return checked_text(what_is_wrong, again)
