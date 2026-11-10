from shiftproof.cases.mutations import Expectation, Family
from shiftproof.cases.targets import Margin
from shiftproof.model import FrozenModel


class KeyEntry(FrozenModel):
    """The right answer to one case.

    A clean case has no family and no margin. Both still have to be written down, or an
    entry with a missing line would pass for a clean one.
    """

    id: str
    family: Family | None
    margin: Margin | None
    answer: tuple[Expectation, ...]
