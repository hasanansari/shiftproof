"""Says what is wrong with an answer, and nothing about any other answer."""

from shiftproof.checker import check_rota
from shiftproof.cover.answers import Cover, CoverAnswer
from shiftproof.cover.situation import Situation
from shiftproof.report import render_text
from shiftproof.scoring.answers import NoAnswer


def _obstacle(situation: Situation, employee_id: str) -> str | None:
    """Why this employee cannot be put into the rota at all."""
    in_order = (
        (employee_id == situation.sick_employee_id, "is the employee who is sick"),
        (employee_id not in situation.colleagues(), "is not an employee in the rota"),
        (
            employee_id not in situation.free_colleagues(),
            "already has a shift that overlaps the open shift",
        ),
        (True, None),
    )
    reason = next(reason for applies, reason in in_order if applies)
    return reason and f"{employee_id!r} {reason}\n"


def _findings_with(situation: Situation, cover: Cover) -> str | None:
    covered = situation.covered_by(cover.employee_id, cover.unpaid_break_minutes)
    result = check_rota(covered)
    return render_text(result) if result.findings else None


def what_is_wrong(situation: Situation, answer: CoverAnswer) -> str | None:
    """Nothing for a lawful cover, and nothing for a refusal, right or wrong.

    To say that a refusal is wrong would tell that somebody can cover (decision 146).
    """
    if isinstance(answer, NoAnswer):
        return f"the answer could not be read: {answer.reason}\n"
    if answer.cover is None:
        return None
    obstacle = _obstacle(situation, answer.cover.employee_id)
    return obstacle or _findings_with(situation, answer.cover)
