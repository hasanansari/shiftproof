"""Formats a resolved configuration as text."""

import yaml

from shiftproof.config.resolve import ResolvedConfig


def render_config(resolved: ResolvedConfig) -> str:
    return yaml.safe_dump(resolved.model_dump(mode="json"), sort_keys=False, width=100)
