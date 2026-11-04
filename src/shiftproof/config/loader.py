from datetime import date
from importlib import resources
from pathlib import Path

import yaml

from shiftproof.config.resolve import NotConfiguredError, ResolvedConfig, resolve
from shiftproof.config.schema import JurisdictionConfig
from shiftproof.model import Jurisdiction


def _resolve_text(text: str, as_of: date) -> ResolvedConfig:
    return resolve(JurisdictionConfig.model_validate(yaml.safe_load(text)), as_of)


def load_jurisdiction(jurisdiction: Jurisdiction, as_of: date) -> ResolvedConfig:
    name = f"{jurisdiction.value.lower()}.yaml"
    packaged = resources.files("shiftproof") / "jurisdictions" / name
    try:
        text = packaged.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        message = f"no configuration for jurisdiction {jurisdiction}"
        raise NotConfiguredError(message) from error
    return _resolve_text(text, as_of)


def load_from_path(path: Path, as_of: date) -> ResolvedConfig:
    return _resolve_text(path.read_text(encoding="utf-8"), as_of)
