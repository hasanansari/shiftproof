from collections import Counter

import pytest
from pydantic import ValidationError

from shiftproof.checker import check_rota
from shiftproof.cover.build import CoverCase, NoVacancyError, build_covers
from shiftproof.cover.key import Bucket, bucket_of
from shiftproof.cover.situation import Situation
from tests.builders import covers


@pytest.fixture(scope="module", params=[1, 2, 3], ids=lambda seed: f"seed {seed}")
def cases(request: pytest.FixtureRequest) -> tuple[CoverCase, ...]:
    return covers(request.param, 2)


@pytest.mark.parametrize(
    ("feasible", "bucket"),
    [(0, "none"), (1, "one"), (2, "few"), (3, "few"), (4, "many"), (7, "many")],
)
def test_bucket_follows_the_number_of_feasible_employees(
    feasible: int, bucket: str
) -> None:
    assert bucket_of(feasible) == bucket


def test_every_bucket_has_as_many_cases(cases: tuple[CoverCase, ...]) -> None:
    assert Counter(case.key.bucket for case in cases) == dict.fromkeys(Bucket, 2)


def test_ids_are_numbers_in_the_shuffled_order(cases: tuple[CoverCase, ...]) -> None:
    ids = [f"cover-{number:03}" for number in range(1, len(cases) + 1)]
    assert [case.key.id for case in cases] == ids
    assert [case.situation.rota.id for case in cases] == ids


def test_vacancy_is_a_shift_that_was_taken_out(cases: tuple[CoverCase, ...]) -> None:
    for case in cases:
        situation = case.situation
        assert case.key.sick_employee_id == situation.sick_employee_id
        # The sick employee could go back into the gap without any finding.
        before = situation.covered_by(situation.sick_employee_id, 45)
        assert check_rota(before).findings == ()
        assert len(situation.rota.employees) == 8


def test_no_two_cases_share_a_base_rota(cases: tuple[CoverCase, ...]) -> None:
    # Removing a shift leaves at least one of the first two employees as they were.
    shifts = [
        frozenset(s for s in case.situation.rota.shifts if s.employee_id == employee_id)
        for case in cases
        for employee_id in ("e01", "e02")
    ]
    assert len(set(shifts)) == len(shifts)


def test_order_of_the_buckets_depends_on_the_seed() -> None:
    orders = {tuple(case.key.bucket for case in covers(seed, 1)) for seed in range(3)}
    assert len(orders) == 3


def test_same_seed_gives_the_same_cases() -> None:
    assert build_covers(4, copies=1) == build_covers(4, copies=1)


def test_search_for_a_vacancy_ends_with_the_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("shiftproof.cover.build.VACANCIES_TO_TRY", 1)
    message = r"cover-\d{3}: none of 1 vacancies falls in bucket (none|one|few|many)"
    with pytest.raises(NoVacancyError, match=message):
        build_covers(1, copies=5)


SITUATION = covers(1, 1)[0].situation.model_dump()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        pytest.param(
            {"sick_employee_id": "e99"},
            "the rota has no employee 'e99'",
            id="sick employee who is not in the rota",
        ),
        pytest.param(
            {
                "vacancy": {
                    "start": "2026-11-04T08:00:00+00:00",
                    "end": "2026-11-04T09:00:00+00:00",
                }
            },
            "vacancy must be longer than 60 minutes",
            id="vacancy no longer than the longest break",
        ),
    ],
)
def test_impossible_situation_is_rejected(
    change: dict[str, object], message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        Situation.model_validate(SITUATION | change)


def test_a_vacancy_a_minute_longer_than_the_longest_break_is_possible() -> None:
    vacancy = {
        "start": "2026-11-04T08:00:00+00:00",
        "end": "2026-11-04T09:01:00+00:00",
    }
    situation = Situation.model_validate(SITUATION | {"vacancy": vacancy})
    assert situation.minutes() == 61
