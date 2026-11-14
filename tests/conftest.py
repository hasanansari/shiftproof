from pathlib import Path
from typing import Any

import pytest
import yaml

from shiftproof.config.schema import JurisdictionConfig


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
