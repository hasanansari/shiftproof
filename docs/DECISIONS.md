# Decisions

1. Develop on Python 3.15 and support 3.11 onwards: use the newest interpreter locally without raising the floor for users.
2. CI tests 3.11, 3.12 and 3.15: the oldest supported version and the development version both need coverage.
3. Domain models are immutable and reject unknown fields: a validated rota stays valid, and a misspelt key fails instead of silently taking a default.
4. Shift and finding times are stored with a fixed UTC offset: Python compares times that share a zone by wall clock, which miscounts across clock changes.
5. A shift may start the instant another ends: back-to-back shifts do not overlap.
6. Time zone names must appear in the IANA list: lookup by name alone ignores case on some filesystems.
7. No `tzdata` dependency, to keep runtime dependencies minimal: a system without a time zone database, such as Windows, is not supported yet.
8. `unpaid_break_minutes` is only checked to be non-negative: a break longer than its shift is left until working time is defined by the rules.
9. `Severity`, `Finding`, `Rule` and the registry live in `model.py`: they are domain types and the module is still small.
10. Findings sort by business date, employee, rule and span, then serialised form: ties can never depend on which rule ran first.
11. Jurisdiction configuration is a read-only mapping for now: its schema will be designed with the first rules.
12. The registry holds one instance of each rule class: rules take no constructor arguments and receive configuration through `check`.
13. Ruff caps McCabe complexity at 4: functions stay small enough to review.
14. Pre-commit hooks call the locked tools through `uv run`: hooks and CI use the same versions.
