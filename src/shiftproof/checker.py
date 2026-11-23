"""Runs every registered rule on a rota."""

from collections.abc import Mapping
from datetime import date

from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.resolve import ResolvedConfig
from shiftproof.model import Finding, FrozenModel, Jurisdiction, Rota
from shiftproof.rules.registry import registered_rules
from shiftproof.selection import part_of


class CheckResult(FrozenModel):
    rota_id: str
    as_of: date | None
    findings: tuple[Finding, ...]


def run_rules(
    rota: Rota, configs: Mapping[Jurisdiction, ResolvedConfig]
) -> tuple[Finding, ...]:
    findings = [
        finding
        for config in configs.values()
        for rule in registered_rules()
        for finding in rule.check(rota, config)
    ]
    return tuple(sorted(findings, key=Finding.sort_key))


def first_business_date(rota: Rota) -> date:
    return min(rota.business_date(shift) for shift in rota.shifts)


def check_rota(rota: Rota, as_of: date | None = None) -> CheckResult:
    if not rota.shifts:
        return CheckResult(rota_id=rota.id, as_of=None, findings=())
    # The rota supplies the date, so a file gives the same result on any day (A15).
    config_date = as_of or first_business_date(rota)
    named = sorted({employee.jurisdiction for employee in rota.employees})
    configs = {name: load_jurisdiction(name, config_date) for name in named}
    findings = run_rules(rota, configs)
    return CheckResult(rota_id=rota.id, as_of=config_date, findings=findings)


def check_employee(rota: Rota, employee_id: str) -> tuple[Finding, ...]:
    """What the whole check finds about one employee, without judging the others."""
    if rota.period is None:
        # Weekly rest would then count the weeks in which any of the others work.
        raise ValueError("the rota has to declare its period")
    own = part_of(rota, employee_id)
    # The parameters are those of the first date in the whole rota.
    return check_rota(own, first_business_date(rota)).findings if own.shifts else ()
