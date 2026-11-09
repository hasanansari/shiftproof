"""Turns results, rotas, cases and input errors into the text for the command line."""

import json
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date

from pydantic import ValidationError
from pydantic_core import ErrorDetails

from shiftproof.cases.build import Case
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


def _as_json(document: object) -> str:
    return json.dumps(document, default=_in_iso_format, indent=2) + "\n"


def render_rota(rota: Rota) -> str:
    # Pydantic would write an offset of +00:00 as Z, which reads as UTC and not as the
    # local time of a rota in London.
    return _as_json(rota.model_dump())


def render_key(cases: Iterable[Case]) -> str:
    return _as_json([case.model_dump(exclude={"rota"}) for case in cases])


def _has_a_violation(case: Case) -> bool:
    return any(each.severity is Severity.VIOLATION for each in case.answer)


def summarise_cases(cases: Sequence[Case]) -> str:
    total = _counted(len(cases), "case", "cases")
    violating = sum(map(_has_a_violation, cases))
    clean = sum(not case.answer for case in cases)
    return f"{total}: {violating} with a violation, {clean} clean\n"


def _error_line(error: ErrorDetails) -> str:
    path = ".".join(map(str, error["loc"]))
    message = error["msg"].removeprefix("Value error, ")
    # An error about the rota as a whole, or about its JSON, has no path.
    return _on_one_line(f"{path}: {message}" if path else message)


def describe_invalid(error: ValidationError) -> str:
    return "\n".join(map(_error_line, error.errors()))
