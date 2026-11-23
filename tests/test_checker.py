from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta

import pytest
from hypothesis import given

from shiftproof.checker import CheckResult, check_employee, check_rota, run_rules
from shiftproof.config.resolve import NotConfiguredError, ResolvedConfig
from shiftproof.model import Employee, Jurisdiction, Period, Rota, Shift
from tests.builders import (
    GB,
    WORKERS,
    shift_from,
    shifts_of_everyone,
    worked,
    worker,
)

CLOSE = ("2026-11-02T15:00", "2026-11-02T23:00")
OPEN = ("2026-11-03T07:00", "2026-11-03T15:00")


def rota_of(employees: Sequence[Employee], shifts: Sequence[Shift]) -> Rota:
    return Rota(id="r1", employees=tuple(employees), shifts=tuple(shifts))


def test_findings_of_every_rule_come_out_in_sort_order() -> None:
    result = check_rota(rota_of([worker()], worked(CLOSE, OPEN)))
    assert [
        (finding.business_date.day, finding.rule_id) for finding in result.findings
    ] == [(2, "breaks"), (2, "daily_rest"), (3, "breaks")]


@given(shifts=shifts_of_everyone())
def test_reversing_employees_and_shifts_changes_nothing(shifts: list[Shift]) -> None:
    forwards = check_rota(rota_of(WORKERS, shifts))
    backwards = check_rota(rota_of(WORKERS[::-1], shifts[::-1]))
    assert forwards == backwards


# Holds every shift that the strategy draws.
AROUND_SPRING_FORWARD = Period(start=date(2026, 3, 23), end=date(2026, 4, 5))


@given(shifts=shifts_of_everyone())
def test_one_employee_is_judged_as_in_the_whole_rota(shifts: list[Shift]) -> None:
    rota = rota_of(WORKERS, shifts).model_copy(update={"period": AROUND_SPRING_FORWARD})
    findings = check_rota(rota).findings
    for employee in WORKERS:
        own = tuple(each for each in findings if each.employee_id == employee.id)
        assert check_employee(rota, employee.id) == own


def test_one_employee_is_not_judged_in_a_rota_without_a_period() -> None:
    with pytest.raises(ValueError, match="has to declare its period"):
        check_employee(rota_of([worker()], worked(CLOSE)), "e1")


def test_one_employee_is_judged_by_the_parameters_of_the_whole_rota(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dates = []

    def load(_: Jurisdiction, as_of: date) -> ResolvedConfig:
        dates.append(as_of)
        return GB

    monkeypatch.setattr("shiftproof.checker.load_jurisdiction", load)
    employees = [worker(), worker(employee_id="e2")]
    rota = rota_of(employees, worked(CLOSE) + worked(OPEN, employee_id="e2"))
    week = Period(start=date(2026, 11, 2), end=date(2026, 11, 8))
    check_employee(rota.model_copy(update={"period": week}), "e2")
    assert dates == [date(2026, 11, 2)]


def test_rules_run_once_for_each_configuration() -> None:
    employees = [worker(), worker(jurisdiction=Jurisdiction.IE, employee_id="e2")]
    shifts = worked(CLOSE) + worked(CLOSE, employee_id="e2")
    # Ireland has no file yet, so Great Britain's figures stand in for it.
    configs = {
        Jurisdiction.GB: GB,
        Jurisdiction.IE: GB.model_copy(update={"jurisdiction": "IE"}),
    }
    findings = run_rules(rota_of(employees, shifts), configs)
    assert [finding.employee_id for finding in findings] == ["e1", "e2"]


def test_employee_of_an_unconfigured_jurisdiction_raises() -> None:
    # Only the first employee works, and the second must still not be skipped.
    employees = [worker(), worker(jurisdiction=Jurisdiction.NI, employee_id="e2")]
    with pytest.raises(NotConfiguredError, match="for jurisdiction NI"):
        check_rota(rota_of(employees, worked(CLOSE)))


@pytest.mark.parametrize("as_of", [None, date(2026, 11, 2)])
def test_rota_without_shifts_needs_no_configuration(as_of: date | None) -> None:
    # Loading configuration for this employee would raise.
    rota = rota_of([worker(jurisdiction=Jurisdiction.NI)], [])
    assert check_rota(rota, as_of) == CheckResult(rota_id="r1", as_of=None, findings=())


def test_configuration_date_is_the_first_business_date() -> None:
    # 23:30 UTC on 1 June is 00:30 on 2 June in London.
    start = datetime(2026, 6, 1, 23, 30, tzinfo=UTC)
    earlier = Shift(employee_id="e1", start=start, end=start + timedelta(hours=1))
    later = shift_from(start + timedelta(days=2), 60, 0, "e1")
    assert check_rota(rota_of([worker()], [later, earlier])).as_of == date(2026, 6, 2)


def test_given_date_replaces_the_first_business_date() -> None:
    rota = rota_of([worker()], worked(CLOSE))
    assert check_rota(rota, date(2010, 1, 1)).as_of == date(2010, 1, 1)
    with pytest.raises(NotConfiguredError, match="applies on 1990-01-01"):
        check_rota(rota, date(1990, 1, 1))
