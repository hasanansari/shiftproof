"""Turns results, rotas and cases into text for the command line and for a model."""

import json
from collections import Counter
from collections.abc import Iterable, Sequence
from datetime import date

from shiftproof.cases.build import Case
from shiftproof.checker import CheckResult
from shiftproof.model import Finding, FrozenModel, Rota, Severity
from shiftproof.wording import counted, on_one_line


def finding_line(finding: Finding) -> str:
    return on_one_line(
        f"{finding.severity} {finding.employee_id} {finding.business_date} "
        f"{finding.rule_id}: {finding.message} [{finding.citation}]"
    )


def _summary(findings: Sequence[Finding]) -> str:
    if not findings:
        return "no findings"
    totals = Counter(finding.severity for finding in findings)
    violations = counted(totals[Severity.VIOLATION], "violation", "violations")
    reviews = counted(totals[Severity.NEEDS_REVIEW], "needs review", "need review")
    return f"{violations}, {reviews}"


def render_text(result: CheckResult) -> str:
    lines = [*map(finding_line, result.findings), _summary(result.findings)]
    return "\n".join(lines) + "\n"


def render_json(result: CheckResult) -> str:
    return result.model_dump_json(indent=2) + "\n"


def _in_iso_format(value: date) -> str:
    return value.isoformat()


def as_json(document: object) -> str:
    return json.dumps(document, default=_in_iso_format, indent=2) + "\n"


def render_rota(rota: Rota) -> str:
    # Pydantic would write an offset of +00:00 as Z, which reads as UTC and not as the
    # local time of a rota in London.
    return as_json(rota.model_dump())


def _on_one_line(value: object) -> str:
    return json.dumps(value, default=_in_iso_format)


def _with_a_line_for_each(value: object) -> str:
    if not isinstance(value, tuple):
        return _on_one_line(value)
    items = ",\n".join(f"    {_on_one_line(item)}" for item in value)
    return f"[\n{items}\n  ]"


def render_by_line(shown: FrozenModel) -> str:
    """The JSON of a case with one employee or shift a line, so a model can point at it.

    The id is left out, because in a set it is the id of the case.
    """
    fields = (
        f'  "{name}": {_with_a_line_for_each(value)}'
        for name, value in shown.model_dump(exclude={"id"}).items()
    )
    return "{\n" + ",\n".join(fields) + "\n}\n"


def render_key(cases: Iterable[Case]) -> str:
    return as_json([case.model_dump(exclude={"rota"}) for case in cases])


def _has_a_violation(case: Case) -> bool:
    return any(each.severity is Severity.VIOLATION for each in case.answer)


def summarise_cases(cases: Sequence[Case]) -> str:
    total = counted(len(cases), "case", "cases")
    violating = sum(map(_has_a_violation, cases))
    clean = sum(not case.answer for case in cases)
    return f"{total}: {violating} with a violation, {clean} clean\n"
