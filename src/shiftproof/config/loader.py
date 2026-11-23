from datetime import date
from functools import cache
from importlib import resources
from pathlib import Path

import yaml

from shiftproof.config.resolve import NotConfiguredError, ResolvedConfig, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.model import Jurisdiction


def _parse(text: str) -> JurisdictionConfig:
    return JurisdictionConfig.model_validate(yaml.safe_load(text))


# Parsing the file takes several times as long as judging a rota with it, and a packaged
# file does not change while the program runs.
@cache
def _packaged(jurisdiction: Jurisdiction) -> JurisdictionConfig:
    name = f"{jurisdiction.value.lower()}.yaml"
    packaged = resources.files("shiftproof") / "jurisdictions" / name
    try:
        text = packaged.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        message = f"no configuration for jurisdiction {jurisdiction}"
        raise NotConfiguredError(message) from error
    return _parse(text)


# The checker asks again for every rota, and nearly always for the same date.
@cache
def load_jurisdiction(jurisdiction: Jurisdiction, as_of: date) -> ResolvedConfig:
    return resolve(_packaged(jurisdiction), as_of)


def load_from_path(path: Path, as_of: date) -> ResolvedConfig:
    return resolve(_parse(path.read_text(encoding="utf-8")), as_of)
