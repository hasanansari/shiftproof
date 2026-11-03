from datetime import date

import pytest

from shiftproof.config.loader import load_jurisdiction
from shiftproof.config.schema import AgeLimit, VersionedEntry
from shiftproof.model import Employee, Jurisdiction
from shiftproof.workers import (
    WorkerClass,
    age_on,
    worker_class,
    young_worker_limits,
)

ON_DATE = date(2026, 11, 2)
GB = load_jurisdiction(Jurisdiction.GB, ON_DATE)
BORN = date(2008, 6, 15)
LEAPLING = date(2008, 2, 29)


@pytest.mark.parametrize(
    ("born", "on_date", "age"),
    [
        pytest.param(BORN, date(2026, 6, 14), 17, id="day before birthday"),
        pytest.param(BORN, date(2026, 6, 15), 18, id="on birthday"),
        pytest.param(BORN, date(2026, 6, 16), 18, id="day after birthday"),
        pytest.param(LEAPLING, date(2026, 2, 28), 17, id="29 Feb, common 28 Feb"),
        pytest.param(LEAPLING, date(2026, 3, 1), 18, id="29 Feb, common 1 Mar"),
        pytest.param(LEAPLING, date(2028, 2, 28), 19, id="29 Feb, leap 28 Feb"),
        pytest.param(LEAPLING, date(2028, 2, 29), 20, id="29 Feb, leap 29 Feb"),
    ],
)
def test_age_on(born: date, on_date: date, age: int) -> None:
    assert age_on(born, on_date) == age


@pytest.mark.parametrize(
    ("born", "expected"),
    [
        pytest.param(date(2011, 11, 3), WorkerClass.CHILD, id="15 tomorrow"),
        pytest.param(date(2011, 11, 2), WorkerClass.CHILD, id="15 today"),
        pytest.param(date(2010, 11, 3), WorkerClass.CHILD, id="16 tomorrow"),
        pytest.param(date(2010, 11, 2), WorkerClass.YOUNG, id="16 today"),
        pytest.param(date(2009, 11, 3), WorkerClass.YOUNG, id="17 tomorrow"),
        pytest.param(date(2009, 11, 2), WorkerClass.YOUNG, id="17 today"),
        pytest.param(date(2008, 11, 3), WorkerClass.YOUNG, id="18 tomorrow"),
        pytest.param(date(2008, 11, 2), WorkerClass.ADULT, id="18 today"),
    ],
)
def test_worker_class_changes_on_the_birthday(
    born: date, expected: WorkerClass
) -> None:
    employee = Employee(id="e1", date_of_birth=born, jurisdiction=Jurisdiction.GB)
    assert worker_class(employee, ON_DATE, GB) is expected


@pytest.mark.parametrize(
    ("born", "limits"),
    [
        pytest.param(
            date(2010, 11, 2),
            (GB.young_worker_under_age, GB.minimum_working_age),
            id="16 today",
        ),
        pytest.param(
            date(2009, 11, 3),
            (GB.young_worker_under_age, GB.minimum_working_age),
            id="17 tomorrow",
        ),
        pytest.param(date(2009, 11, 2), (GB.young_worker_under_age,), id="17 today"),
        pytest.param(date(2008, 11, 3), (GB.young_worker_under_age,), id="18 tomorrow"),
    ],
)
def test_minimum_working_age_matters_only_at_exactly_that_age(
    born: date, limits: tuple[VersionedEntry[AgeLimit], ...]
) -> None:
    employee = Employee(id="e1", date_of_birth=born, jurisdiction=Jurisdiction.GB)
    assert young_worker_limits(employee, ON_DATE, GB) == limits
