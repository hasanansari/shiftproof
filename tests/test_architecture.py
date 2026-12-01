import ast
import re
from itertools import chain
from pathlib import Path
from zipfile import ZipFile

import pytest
from hatchling.builders.wheel import WheelBuilder

from shiftproof import __version__
from shiftproof.model import Jurisdiction

ROOT = Path(__file__).parents[1]
PACKAGE = ROOT / "src" / "shiftproof"
MODEL_RUNNER = PACKAGE / "runner"
EXPERIMENTS = ROOT / "experiments"


def modules_named_by(node: ast.AST) -> list[str]:
    if isinstance(node, ast.ImportFrom):
        return [str(node.module)]
    aliases = node.names if isinstance(node, ast.Import) else []
    return [alias.name for alias in aliases]


def modules_of_inspect_ai(path: Path) -> list[list[str]]:
    nodes = ast.walk(ast.parse(path.read_text(encoding="utf-8")))
    names = chain.from_iterable(map(modules_named_by, nodes))
    return [name.split(".") for name in names if name.split(".")[0] == "inspect_ai"]


def test_only_the_model_runner_may_import_inspect_ai() -> None:
    sources = list(PACKAGE.rglob("*.py"))
    offenders = [
        path.relative_to(PACKAGE).as_posix()
        for path in sources
        if MODEL_RUNNER not in path.parents and modules_of_inspect_ai(path)
    ]
    assert sources
    assert offenders == []


def test_the_package_imports_no_experiment() -> None:
    experiments = {path.stem for path in EXPERIMENTS.glob("*.py")}
    assert experiments
    for path in PACKAGE.rglob("*.py"):
        nodes = ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        named = {
            name.split(".")[0]
            for name in chain.from_iterable(map(modules_named_by, nodes))
        }
        assert not named & {"experiments", *experiments}, path


@pytest.fixture(scope="module")
def wheel(tmp_path_factory: pytest.TempPathFactory) -> set[str]:
    """The names of the files in the wheel, which is built as `uv build` does it."""
    directory = tmp_path_factory.mktemp("dist")
    (built,) = WheelBuilder(str(ROOT)).build(directory=str(directory))
    return set(ZipFile(built).namelist())


def test_the_wheel_holds_the_package_and_nothing_else(wheel: set[str]) -> None:
    folders = {name.split("/")[0] for name in wheel}
    assert folders == {"shiftproof", f"shiftproof-{__version__}.dist-info"}


def test_the_wheel_has_every_jurisdiction_file(wheel: set[str]) -> None:
    files = {path.name for path in (PACKAGE / "jurisdictions").iterdir()}
    assert {"gb.yaml", "ie.yaml"} <= files
    assert {f"shiftproof/jurisdictions/{name}" for name in files} <= wheel


def test_the_model_runner_imports_nothing_private_from_inspect_ai() -> None:
    modules = [
        parts
        for path in MODEL_RUNNER.glob("*.py")
        for parts in modules_of_inspect_ai(path)
    ]
    assert modules
    assert [parts for parts in modules if any(part[0] == "_" for part in parts)] == []


RULE_CODE = [
    *(PACKAGE / "rules").glob("*.py"),
    *(
        PACKAGE / f"{name}.py"
        for name in ("selection", "workers", "checker", "rest_readings", "weeks")
    ),
]
COUNTRIES = re.compile(
    rf"\b({'|'.join(Jurisdiction)})\b|britain|british|ireland|irish", re.IGNORECASE
)


@pytest.mark.parametrize("path", RULE_CODE, ids=lambda path: path.stem)
def test_code_that_judges_a_rota_names_no_jurisdiction(path: Path) -> None:
    assert COUNTRIES.findall(path.read_text(encoding="utf-8")) == []
