"""Turns results, rotas and input errors into the text the command line prints."""

import json
from collections import Counter
from collections.abc import Sequence
from datetime import date

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from shiftproof.checker import CheckResult
from shiftproof.model import Finding, Rota, Severity


def _on_one_line(text: str) -> str:
    # Ids and field names come from the rota file and may contain line breaks.
    return " ".join(text.split())


def _finding_line(finding: Finding) -> str:
    return _on_one_line(
        f"{finding.severity} {finding.employee_id} {finding.business_date} "
        f"{finding.rule_id}: {finding.message} [{finding.citation}]"
    )


def _counted(count: int, one: str, several: str) -> str:
    return f"{count} {one if count == 1 else several}"


def _summary(findings: Sequence[Finding]) -> str:
    if not findings:
        return "no findings"
    totals = Counter(finding.severity for finding in findings)
    violations = _counted(totals[Severity.VIOLATION], "violation", "violations")
    reviews = _counted(totals[Severity.NEEDS_REVIEW], "needs review", "need review")
    return f"{violations}, {reviews}"


def render_text(result: CheckResult) -> str:
    lines = [*map(_finding_line, result.findings), _summary(result.findings)]
    return "\n".join(lines) + "\n"


def render_json(result: CheckResult) -> str:
    return result.model_dump_json(indent=2) + "\n"


def _in_iso_format(value: date) -> str:
    return value.isoformat()


def render_rota(rota: Rota) -> str:
    # Pydantic would write an offset of +00:00 as Z, which reads as UTC and not as the
    # local time of a rota in London.
    return json.dumps(rota.model_dump(), default=_in_iso_format, indent=2) + "\n"


def _error_line(error: ErrorDetails) -> str:
    path = ".".join(map(str, error["loc"]))
    message = error["msg"].removeprefix("Value error, ")
    # An error about the rota as a whole, or about its JSON, has no path.
    return _on_one_line(f"{path}: {message}" if path else message)


def describe_invalid(error: ValidationError) -> str:
    return "\n".join(map(_error_line, error.errors()))
