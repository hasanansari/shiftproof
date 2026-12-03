"""Two sets of each suite with the same case ids, and answers to the first of them."""

import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

from typer.testing import CliRunner, Result

from shiftproof.case_set import set_fingerprint
from shiftproof.cli import app
from shiftproof.cover.key import CoverKeyEntry, read_cover_key
from shiftproof.roster.key import read_roster_key
from shiftproof.scoring.key import read_key

UNREADABLE = "I do not know."


def right_claims(key: bytes) -> dict[str, object]:
    return {
        entry.id: {
            "claims": [
                each.model_dump(mode="json", exclude={"severity"})
                for each in entry.answer
            ]
        }
        for entry in read_key(key)
    }


def _right_cover(entry: CoverKeyEntry) -> object:
    if not entry.feasible:
        return None
    chosen = entry.feasible[0]
    unpaid = chosen.outcomes[0].shortest_break
    return {"employee_id": chosen.employee_id, "unpaid_break_minutes": unpaid}


def right_covers(key: bytes) -> dict[str, object]:
    return {entry.id: {"cover": _right_cover(entry)} for entry in read_cover_key(key)}


def right_rosters(key: bytes) -> dict[str, object]:
    return {
        entry.id: {"assignments": entry.model_dump(mode="json")["reference"]}
        for entry in read_roster_key(key)
    }


def _as_text(entry: object) -> str:
    return entry if isinstance(entry, str) else json.dumps(entry)


class Suite(NamedTuple):
    build: Sequence[str]
    group: Sequence[str]
    case_directory: str
    right_answers: Callable[[bytes], dict[str, object]]


SUITES = {
    "suite a": Suite(["cases"], [], "rotas", right_claims),
    "suite b": Suite(["cover", "build"], ["cover"], "cases", right_covers),
    "suite c": Suite(["roster", "build"], ["roster"], "cases", right_rosters),
}


def command(*arguments: object) -> Result:
    return CliRunner().invoke(app, [str(argument) for argument in arguments])


class BuiltSets(NamedTuple):
    suite: Suite
    first: Path
    second: Path

    def fingerprint(self, directory: Path) -> str:
        return set_fingerprint(directory / self.suite.case_directory)

    def right_answers(self) -> dict[str, object]:
        return self.suite.right_answers((self.first / "key.json").read_bytes())

    def everywhere(self, mark: str) -> str:
        return mark * len(self.right_answers())

    def run(self, marks: str) -> dict[str, object]:
        """A mark for each case: + is right, - cannot be read, . has no entry."""
        in_order = sorted(self.right_answers().items())
        return {
            case_id: right if mark == "+" else UNREADABLE
            for mark, (case_id, right) in zip(marks, in_order, strict=False)
            if mark != "."
        }

    def answers(
        self, name: str, *marks: str, changes: Mapping[str, object] | None = None
    ) -> Path:
        """The set is asked about as many cases as there are marks."""
        meta = {
            "model": f"maker/{name}",
            "prompt_version": "v1",
            "rules": "given",
            "epochs": len(marks),
            "cases": len(marks[0]),
            "set": self.fingerprint(self.first),
        }
        document = {
            "meta": {**meta, **(changes or {})},
            "runs": [{"cases": self.run(each)} for each in marks],
        }
        path = self.first.parent / f"{name}.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def tried_twice(self, name: str, first: str, final: str) -> Path:
        path = self.answers(name, final, changes={"attempts": 2})
        document = json.loads(path.read_text(encoding="utf-8"))
        (run,) = document["runs"]
        run["attempts"] = {
            case_id: [_as_text(entry), _as_text(run["cases"][case_id])]
            for case_id, entry in self.run(first).items()
        }
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def command(self, name: str, directory: Path, *arguments: object) -> Result:
        return command(*self.suite.group, name, directory / "key.json", *arguments)

    def run_command(self, *options: object) -> Result:
        return command(*self.suite.group, "run", self.first, *options)

    def export(self, log: Path, out: Path) -> Result:
        return command(*self.suite.group, "export", log, "--out", out)


def build_sets(suite: Suite, directory: Path) -> BuiltSets:
    sets = BuiltSets(suite, directory / "seed-1", directory / "seed-2")
    for seed, out in enumerate((sets.first, sets.second), start=1):
        options = ("--seed", seed, "--copies", 1, "--out", out)
        assert command(*suite.build, *options).exit_code == 0
    return sets
