import ast
from itertools import chain
from pathlib import Path

PACKAGE = Path(__file__).parents[1] / "src" / "shiftproof"
MODEL_RUNNER = PACKAGE / "runner"


def modules_named_by(node: ast.AST) -> list[str]:
    if isinstance(node, ast.ImportFrom):
        return [str(node.module)]
    aliases = node.names if isinstance(node, ast.Import) else []
    return [alias.name for alias in aliases]


def imports_inspect_ai(path: Path) -> bool:
    nodes = ast.walk(ast.parse(path.read_text(encoding="utf-8")))
    names = chain.from_iterable(map(modules_named_by, nodes))
    return any(name.split(".")[0] == "inspect_ai" for name in names)


def test_only_the_model_runner_may_import_inspect_ai() -> None:
    sources = list(PACKAGE.rglob("*.py"))
    offenders = [
        path.relative_to(PACKAGE).as_posix()
        for path in sources
        if MODEL_RUNNER not in path.parents and imports_inspect_ai(path)
    ]
    assert sources
    assert offenders == []
