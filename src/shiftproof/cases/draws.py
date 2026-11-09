"""Random choices that come out the same on every Python version."""

from collections.abc import Sequence
from random import Random
from typing import TypeVar

ItemT = TypeVar("ItemT")


def pick(options: Sequence[ItemT], random: Random) -> ItemT:
    # The other methods of Random have changed between Python versions.
    return options[int(random.random() * len(options))]
