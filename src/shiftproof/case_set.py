"""Says which set some answers belong to, because case ids repeat in every set."""

import os
from enum import StrEnum
from hashlib import sha256
from operator import attrgetter
from pathlib import Path
from typing import Annotated

from pydantic import Field, NonNegativeInt, PositiveInt

from shiftproof import __version__
from shiftproof.model import FrozenModel

MANIFEST = "manifest.json"

# Enough to tell two sets apart in a message.
SHOWN = 12

Fingerprint = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class Suite(StrEnum):
    A = "a"
    B = "b"
    C = "c"


class Manifest(FrozenModel):
    suite: Suite
    seed: NonNegativeInt
    copies: PositiveInt
    cases: PositiveInt
    # The version of shiftproof that wrote the set.
    generator: str
    fingerprint: Fingerprint


def shortened(fingerprint: str) -> str:
    return fingerprint[:SHOWN]


def case_files(case_directory: Path) -> list[Path]:
    return sorted(case_directory.glob("*.json"), key=attrgetter("name"))


def set_fingerprint(case_directory: Path) -> str:
    """The sha256 of all case files. The key and the manifest lie outside.

    Each file adds its name, a zero byte, its size in decimal digits, a zero byte and
    its content. No file name can hold a zero byte, and the size says where the content
    ends, so different files never give the same input.
    """
    digest = sha256()
    for path in case_files(case_directory):
        content = path.read_bytes()
        digest.update(b"%b\0%d\0" % (os.fsencode(path.name), len(content)))
        digest.update(content)
    return digest.hexdigest()


def manifest_of(case_directory: Path, suite: Suite, seed: int, copies: int) -> Manifest:
    return Manifest(
        suite=suite,
        seed=seed,
        copies=copies,
        cases=len(case_files(case_directory)),
        generator=__version__,
        fingerprint=set_fingerprint(case_directory),
    )
