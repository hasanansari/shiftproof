"""The settings of a run under the names that Inspect has for them."""

from inspect_ai.model import GenerateConfig

from shiftproof.scoring.settings import Settings


def config_for(settings: Settings, max_connections: int | None) -> GenerateConfig:
    return GenerateConfig(
        max_tokens=settings.max_tokens,
        reasoning_effort=settings.reasoning_effort,
        temperature=settings.temperature,
        seed=settings.sampling_seed,
        max_connections=max_connections,
    )


def settings_in(config: GenerateConfig) -> dict[str, object]:
    """Not checked yet, because a log can come from anywhere."""
    return {
        "max_tokens": config.max_tokens,
        "reasoning_effort": config.reasoning_effort,
        "temperature": config.temperature,
        "sampling_seed": config.seed,
    }
