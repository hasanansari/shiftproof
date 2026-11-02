from datetime import date

import pytest

from shiftproof.config.resolve import ResolvedConfig, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.model import Finding, Rota
from shiftproof.rules import registry


@pytest.fixture
def empty_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "_registry", [])


@pytest.mark.usefixtures("empty_registry")
def test_register_rule_adds_a_usable_instance(zz_config: JurisdictionConfig) -> None:
    @registry.register_rule
    class NeverFinds:
        def check(
            self, rota: Rota, jurisdiction_config: ResolvedConfig
        ) -> list[Finding]:
            return []

    (rule,) = registry.registered_rules()
    assert isinstance(rule, NeverFinds)
    resolved = resolve(zz_config, date(2026, 1, 1))
    assert rule.check(Rota(id="r1", employees=(), shifts=()), resolved) == []
