# Decisions

1. Develop on Python 3.15 and support 3.11 onwards: use the newest interpreter locally without raising the floor for users.
2. CI tests 3.11, 3.12 and 3.15: the oldest supported version and the development version both need coverage.
3. Domain models are immutable and reject unknown fields: a validated rota stays valid, and a misspelt key fails instead of silently taking a default.
4. Shift and finding times are stored with a fixed UTC offset: Python compares times that share a zone by wall clock, which miscounts across clock changes.
5. A shift may start the instant another ends: back-to-back shifts do not overlap.
6. Time zone names must appear in the IANA list: lookup by name alone ignores case on some filesystems.
7. No `tzdata` dependency, to keep runtime dependencies minimal: a system without a time zone database, such as Windows, is not supported yet.
8. An unpaid break must be shorter than its shift: a longer one would give zero or negative working time and could hide hours.
9. `Severity`, `Finding`, `Rule` and the registry live in `model.py`: they are domain types and the module is still small.
10. Findings sort by business date, employee, rule and span, then serialised form: ties can never depend on which rule ran first.
11. Jurisdiction configuration is a read-only mapping for now: its schema will be designed with the first rules.
12. The registry holds one instance of each rule class: rules take no constructor arguments and receive configuration through `check`.
13. Ruff caps McCabe complexity at 4: functions stay small enough to review.
14. Pre-commit hooks call the locked tools through `uv run`: hooks and CI use the same versions.
15. Ruff also runs PLR, RET and PERF, capping arguments at 5, branches at 5, returns at 3 and statements at 15: size limits are enforced by tooling. Tests may compare against literal values.
16. The rule protocol and registry moved to `rules/registry.py`, replacing 9: rules depend on configuration, and `model.py` importing it was circular.
17. Age bands are dated, sourced entries like the rule parameters: they are legal figures too.
18. Breaks are a list of thresholds: section 12 of Ireland's Organisation of Working Time Act 1997, as enacted, sets two, and adding Ireland must not need code.
19. Weekly rest is a list of alternatives, each a number of rest periods within a window: regulation 11 allows two 24 hour periods per fortnight as well as one of 48.
20. Young worker hour caps have no adult values: they apply to young workers only.
21. A jurisdiction file names itself with any two-letter code: a fictional one proves the loader is not tied to Great Britain. Employees stay limited to the known codes.
22. `minimum_working_age` is 16 and UNVERIFIED: compulsory school age ends on a date, not at an age.
23. Young worker hours are UNVERIFIED although 8 and 40 match GOV.UK: no page that was opened states the start date.
24. Weekly rest cites a copy of the Regulations as made: GOV.UK omits one adult option.
25. A 29 February birthday falls on 1 March in other years: one consistent choice.
26. Rules receive a `ResolvedConfig`, replacing 11: parameters arrive typed, dated and sourced.
27. `config` prints the resolved model as YAML: no formatting code per parameter group.
28. `--as-of` is required: output never depends on the day the command runs.
29. The model runner will be `shiftproof.runner`, the only package that may import `inspect_ai`.
30. Daily rest looks at the 24 hours from every shift start and merges failing windows that overlap: a short rest can sit in several windows but is reported once. The reading of the law is in A6 to A10.
31. Daily rest windows that only touch stay separate, because a window excludes its end: a 14 hour shift at the same time every day gives one finding per day.
32. A CHILD is skipped shift by shift, not for the whole rota: an employee who reaches the minimum working age part way through is judged from that day.
33. A merged finding takes its date, required hours and severity from its first window: if the worker turns 18 inside it, that window is the stricter one.
34. A daily rest finding for a young worker is NEEDS_REVIEW while the age bands are UNVERIFIED, because a wrong band could undo it. An adult's is not affected, because adults need the least rest. Superseded by 38.
35. `rules/__init__.py` imports every rule module: rules register on import, and one left out would never run.
36. The helpers that build a finding take a `SourcedEntry` protocol and an `Occurrence` value: mypy checks every call, which it could not do while they took `Any` and `**details`.
37. The young worker upper bound and the minimum working age are separate entries: the Regulations state 18, while 16 only approximates the end of compulsory school age.
38. A daily rest finding for a 17-year-old is a VIOLATION and one for a 16-year-old is NEEDS_REVIEW, replacing 34: everyone in Great Britain has passed school-leaving age by 17, but a 16-year-old may not have. An adult's finding depends on neither age limit, because adults need the least rest.
