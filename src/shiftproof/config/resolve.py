"""Chooses which entry of each parameter group applies on a date."""

from collections.abc import Sequence
from datetime import date

from shiftproof.config.schema import (
    BreakParams,
    DailyRestParams,
    JurisdictionConfig,
    ParameterStatus,
    ParamsT,
    VersionedEntry,
    WeeklyRestParams,
    WorkerAgeBands,
    YoungWorkerHoursParams,
)
from shiftproof.model import FrozenModel

_SELECTABLE = (ParameterStatus.IN_FORCE, ParameterStatus.UNVERIFIED)


class ResolvedConfig(FrozenModel):
    jurisdiction: str
    as_of: date
    age_bands: VersionedEntry[WorkerAgeBands]
    daily_rest: VersionedEntry[DailyRestParams]
    breaks: VersionedEntry[BreakParams]
    weekly_rest: VersionedEntry[WeeklyRestParams]
    young_worker_hours: VersionedEntry[YoungWorkerHoursParams]


def _applies(entry: VersionedEntry[ParamsT], as_of: date) -> bool:
    return entry.status in _SELECTABLE and entry.effective_from <= as_of


def _latest_entry(
    group: str, history: Sequence[VersionedEntry[ParamsT]], as_of: date
) -> VersionedEntry[ParamsT]:
    applicable = [entry for entry in history if _applies(entry, as_of)]
    if not applicable:
        raise ValueError(f"no {group} entry applies on {as_of}")
    return applicable[-1]


def resolve(config: JurisdictionConfig, as_of: date) -> ResolvedConfig:
    histories = dict(config)
    jurisdiction = histories.pop("jurisdiction")
    entries = {
        group: _latest_entry(group, history, as_of)
        for group, history in histories.items()
    }
    return ResolvedConfig(jurisdiction=jurisdiction, as_of=as_of, **entries)
