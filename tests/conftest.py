from pathlib import Path
from shutil import copytree
from typing import Any

import pytest
import yaml

from shiftproof.config.schema import JurisdictionConfig
from tests.built_sets import SUITES, WITH_RESULTS, BuiltSets, build_sets


@pytest.fixture
def zz_path() -> Path:
    return Path(__file__).parent / "fixtures" / "zz.yaml"


@pytest.fixture
def zz_document(zz_path: Path) -> dict[str, Any]:
    document: dict[str, Any] = yaml.safe_load(zz_path.read_text(encoding="utf-8"))
    return document


@pytest.fixture
def zz_config(zz_document: dict[str, Any]) -> JurisdictionConfig:
    return JurisdictionConfig.model_validate(zz_document)


@pytest.fixture
def counted_without_the_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Inspect's mock would otherwise download a vocabulary to count tokens with."""

    async def count(_: object, text: str) -> int:
        return len(text.split())

    counter = "inspect_ai.model._providers.mockllm.MockLLM.count_text_tokens"
    monkeypatch.setattr(counter, count, raising=False)


@pytest.fixture(scope="session", params=WITH_RESULTS)
def sets_built_once(
    request: pytest.FixtureRequest, tmp_path_factory: pytest.TempPathFactory
) -> BuiltSets:
    return build_sets(SUITES[request.param], tmp_path_factory.mktemp("sets"))


@pytest.fixture
def sets(sets_built_once: BuiltSets, tmp_path: Path) -> BuiltSets:
    """Copies, because some of the tests change a set."""
    suite, *directories = sets_built_once
    first, second = (
        Path(copytree(directory, tmp_path / directory.name))
        for directory in directories
    )
    return BuiltSets(suite, first, second)
