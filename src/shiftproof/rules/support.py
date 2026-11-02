from typing import Any

from shiftproof.config.schema import ParameterStatus, VersionedEntry
from shiftproof.model import Finding, Severity


def severity_for(*entries: VersionedEntry[Any]) -> Severity:
    if any(entry.status is ParameterStatus.UNVERIFIED for entry in entries):
        return Severity.NEEDS_REVIEW
    return Severity.VIOLATION


def build_finding(
    cited: VersionedEntry[Any], *also_used: VersionedEntry[Any], **details: Any
) -> Finding:
    return Finding(
        severity=severity_for(cited, *also_used),
        citation=cited.source.citation,
        **details,
    )
