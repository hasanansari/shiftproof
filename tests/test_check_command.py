import json
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner, Result

from shiftproof.checker import CheckResult, check_rota
from shiftproof.cli import app
from shiftproof.model import Rota

ADULT = {"id": "e1", "date_of_birth": "1990-01-01", "jurisdiction": "GB"}
SHIFT = {
    "employee_id": "e1",
    "start": "2026-11-02T09:00:00Z",
    "end": "2026-11-02T16:30:00Z",
}
ENDS_FIRST = SHIFT | {"end": "2026-11-02T08:00:00Z"}
NO_OFFSET = SHIFT | {"start": "2026-11-02T09:00:00"}
IN_1990 = SHIFT | {"start": "1990-11-02T09:00:00Z", "end": "1990-11-02T10:00:00Z"}
IN_YEAR_1 = SHIFT | {
    "start": "0001-01-01T00:30:00+01:00",
    "end": "0001-01-01T09:00:00Z",
}
IN_9999 = SHIFT | {"start": "9999-12-31T09:00:00Z", "end": "9999-12-31T10:00:00Z"}


def document(
    *shifts: dict[str, str],
    employees: Sequence[dict[str, str]] = (ADULT,),
    period: dict[str, str] | None = None,
) -> bytes:
    rota = {"id": "r1", "period": period, "employees": employees, "shifts": shifts}
    return json.dumps(rota).encode()


@pytest.fixture
def rota_file(tmp_path: Path) -> Path:
    return tmp_path / "rota.json"


def run_check(*arguments: str | Path) -> Result:
    return CliRunner().invoke(app, ["check", *map(str, arguments)])


def assert_refused(result: Result, message: str) -> None:
    assert result.exit_code == 2
    assert result.stdout == ""
    assert result.stderr == f"{message}\n"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param(
            document(SHIFT, ENDS_FIRST),
            "shifts.1: shift end must be after shift start",
            id="shift that ends first",
        ),
        pytest.param(
            document(NO_OFFSET, ENDS_FIRST),
            "shifts.0.start: Input should have timezone info\n"
            "shifts.1: shift end must be after shift start",
            id="two errors",
        ),
        pytest.param(
            document(SHIFT | {"no\nsuch": "field"}),
            "shifts.0.no such: Extra inputs are not permitted",
            id="line break in a field name",
        ),
        pytest.param(
            document(SHIFT, employees=[ADULT, ADULT]),
            "duplicate employee ids: ['e1']",
            id="error about the whole rota",
        ),
        pytest.param(
            document(SHIFT, employees=[ADULT | {"jurisdiction": "NI"}]),
            "no configuration for jurisdiction NI",
            id="jurisdiction without configuration",
        ),
        pytest.param(
            document(IN_1990),
            "no young_worker_under_age entry applies on 1990-11-02",
            id="before the first parameters",
        ),
        pytest.param(document(IN_9999), "date value out of range", id="year 9999"),
        pytest.param(
            document(SHIFT, period={"start": "2026-11-03", "end": "2026-11-09"}),
            "shift of employee 'e1' starting 2026-11-02T09:00:00+00:00 "
            "is outside the period 2026-11-03 to 2026-11-09",
            id="shift outside the period",
        ),
        pytest.param(
            document(SHIFT, period={"start": "2026-11-09", "end": "2026-11-02"}),
            "period: end must not be before start",
            id="period that ends first",
        ),
        pytest.param(
            document(IN_YEAR_1, period={"start": "0001-01-01", "end": "0001-01-07"}),
            "date value out of range",
            id="year 1 with a period",
        ),
    ],
)
def test_rota_that_cannot_be_judged(
    rota_file: Path, content: bytes, message: str
) -> None:
    rota_file.write_bytes(content)
    assert_refused(run_check(rota_file), message)


@pytest.mark.parametrize("content", [b"{", b"", b'{"id": "\xff"}'])
def test_file_that_is_not_json(rota_file: Path, content: bytes) -> None:
    rota_file.write_bytes(content)
    result = run_check(rota_file)
    (line,) = result.stderr.splitlines()
    assert line.startswith("Invalid JSON: ")
    assert_refused(result, line)


def test_missing_file(rota_file: Path) -> None:
    message = f"cannot read {rota_file}: No such file or directory"
    assert_refused(run_check(rota_file), message)


def test_directory_in_place_of_a_file(tmp_path: Path) -> None:
    assert_refused(run_check(tmp_path), f"cannot read {tmp_path}: Is a directory")


def test_json_output_parses_back_into_the_result(rota_file: Path) -> None:
    rota_file.write_bytes(document(SHIFT))
    result = run_check(rota_file, "--format", "json")
    expected = check_rota(Rota.model_validate_json(document(SHIFT)))
    assert result.exit_code == 1
    assert CheckResult.model_validate_json(result.stdout) == expected


@pytest.mark.parametrize(
    ("options", "as_of"),
    [
        pytest.param([], date(2026, 11, 2), id="first business date"),
        pytest.param(["--as-of", "2010-01-01"], date(2010, 1, 1), id="given date"),
    ],
)
def test_as_of_replaces_the_default_date(
    rota_file: Path, options: list[str], as_of: date
) -> None:
    rota_file.write_bytes(document(SHIFT))
    result = run_check(rota_file, "--format", "json", *options)
    assert CheckResult.model_validate_json(result.stdout).as_of == as_of
