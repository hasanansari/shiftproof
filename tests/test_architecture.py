import ast
from collections.abc import Iterator
from pathlib import Path

PACKAGE = Path(__file__).parents[1] / "src" / "shiftproof"
MODEL_RUNNER = PACKAGE / "runner"


def imported_modules(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        if isinstance(node, ast.ImportFrom):
            yield node.module or ""


def imports_inspect_ai(path: Path) -> bool:
    return any(name.split(".")[0] == "inspect_ai" for name in imported_modules(path))


def test_only_the_model_runner_may_import_inspect_ai() -> None:
    sources = list(PACKAGE.rglob("*.py"))
    offenders = [
        path.relative_to(PACKAGE).as_posix()
        for path in sources
        if MODEL_RUNNER not in path.parents and imports_inspect_ai(path)
    ]
    assert sources
    assert offenders == []
