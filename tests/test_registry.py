from datetime import date
from pathlib import Path

import pytest

from shiftproof.config.resolve import ResolvedConfig, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.model import Finding, Rota
from shiftproof.rules import registry
from tests.builders import GB


@pytest.fixture
def empty_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(registry, "_registry", [])


@pytest.mark.usefixtures("empty_registry")
def test_register_rule_adds_a_usable_instance(zz_config: JurisdictionConfig) -> None:
    @registry.register_rule
    class NeverFinds:
        rule_id = "never_finds"

        def check(
            self, rota: Rota, jurisdiction_config: ResolvedConfig
        ) -> list[Finding]:
            return []

    (rule,) = registry.registered_rules()
    assert registry.registered_rule_ids() == ("never_finds",)
    assert isinstance(rule, NeverFinds)
    resolved = resolve(zz_config, date(2026, 1, 1))
    assert rule.check(Rota(id="r1", employees=(), shifts=()), resolved) == []


def test_findings_carry_the_id_of_the_rule_that_made_them() -> None:
    examples = (Path(__file__).parents[1] / "examples" / "rotas").glob("*.json")
    rotas = [Rota.model_validate_json(path.read_bytes()) for path in examples]
    found_by = {
        (rule.rule_id, finding.rule_id)
        for rule in registry.registered_rules()
        for rota in rotas
        for finding in rule.check(rota, GB)
    }
    ids = ("breaks", "daily_rest", "weekly_rest", "young_hours")
    assert found_by == {(rule_id, rule_id) for rule_id in ids}
    assert registry.registered_rule_ids() == ids
