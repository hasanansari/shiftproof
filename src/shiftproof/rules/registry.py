"""The rule interface and the registry of rules."""

from typing import Protocol, TypeVar

from shiftproof.config.resolve import ResolvedConfig
from shiftproof.model import Finding, Rota


class Rule(Protocol):
    def check(
        self, rota: Rota, jurisdiction_config: ResolvedConfig
    ) -> list[Finding]: ...


_RuleType = TypeVar("_RuleType", bound=Rule)

_registry: list[Rule] = []


def register_rule(rule_class: type[_RuleType]) -> type[_RuleType]:
    _registry.append(rule_class())
    return rule_class


def registered_rules() -> tuple[Rule, ...]:
    return tuple(_registry)
