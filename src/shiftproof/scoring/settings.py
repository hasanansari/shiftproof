"""What a run asked of a model besides its text."""

from typing import Annotated, Literal

from pydantic import Field, NonNegativeInt, PositiveInt, model_serializer

from shiftproof.model import FrozenModel

Effort = Literal["low", "medium", "high"]
Temperature = Annotated[float, Field(ge=0, le=2, allow_inf_nan=False)]


def _in_words(value: int | float | str) -> str:
    return value if isinstance(value, str) else f"{value:,}"


class Settings(FrozenModel):
    """A provider can ignore any of them, and a file cannot tell whether it did."""

    max_tokens: PositiveInt | None = None
    reasoning_effort: Effort | None = None
    temperature: Temperature | None = None
    sampling_seed: NonNegativeInt | None = None

    @model_serializer
    def given(self) -> dict[str, int | float | str]:
        return {name: value for name, value in self if value is not None}

    def words(self) -> list[str]:
        return [
            f"{name.replace('_', ' ')} {_in_words(value)}"
            for name, value in self.given().items()
        ]
