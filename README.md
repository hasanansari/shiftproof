# shiftproof

An eval harness for LLM agents that write shift rotas, where deterministic Python does all of the checking and no model judges compliance.

Someone closes at 23:00 and opens at 07:00 the next day. That leaves 8 hours of rest, and daily rest for an adult has to be 11. A language model can write a rota that reads well and still has that gap in it, and asking another model to judge the rota gives a verdict that is hard to reproduce or audit.

Here the agent only proposes. It answers with a rota as JSON, the JSON is validated before anything reads it, and plain code does all of the checking and arithmetic. If an adult works 15:00 to 23:00 and then 07:00 to 15:00, the daily rest rule returns one VIOLATION, which cites the Working Time Regulations 1998, reg. 10, and says:

```text
longest rest in the 24 hours from a shift start is 8h00m, 11h required
```

## Where it stands

It is early. There are two rules, daily rest and breaks, and although both can be called from Python, no command runs them on a rota yet. There are no agents, generators or scoring.

What you can run is the test suite, and a command that prints the Great Britain parameters for a date with the source and status of each. You need uv.

```sh
uv sync
uv run pytest
uv run shiftproof config GB --as-of 2026-06-01
```

Once the dependencies are installed, the package and its tests need no network and no API key.

## Limits

There are two rules so far and one jurisdiction, Great Britain. Ireland is meant to follow as configuration alone, and US law is out of scope. The minimum working age and the young worker hour caps are still UNVERIFIED, so a finding that relies on either one is marked NEEDS_REVIEW.

A finding can describe a lawful rota. The Regulations relax both rules in some cases, for example daily rest when work is split up over the day, and those derogations are not modelled because they depend on facts a rota does not hold. The rota has no field for a paid break, so a shift whose only break is paid is reported as having none. A night shift counts wholly toward the day it starts, although the Regulations define a day as midnight to midnight (A12 in ASSUMPTIONS.md).

A clean result can also hide a short night. I read regulation 10 as asking for one long enough rest anywhere in the 24 hours from a shift start (A7). An adult who works 20:00 to 23:00 and then 05:00 to 09:00 passes, because the 11 hours from 09:00 to 20:00 are free, although the night between the two shifts is only 6 hours. GOV.UK and Acas describe 11 hours between working days, which would not allow it. A later rule may flag rotas like that one for review.

This is a toy harness and not legal advice, and it must not be used to decide whether a real rota is lawful.

## Development

The package supports Python 3.11 and later. I develop on 3.15, which uv downloads if it is missing. CI runs the tests and these checks:

```sh
uv run ruff check
uv run ruff format --check
uv run mypy
```

`uv run pre-commit install` sets up a hook that lints, formats and type checks on each commit.

License: MIT, see [LICENSE](LICENSE).

The design is in [docs/DESIGN.md](docs/DESIGN.md), the individual choices are in [docs/DECISIONS.md](docs/DECISIONS.md), the reading of the law is in [ASSUMPTIONS.md](ASSUMPTIONS.md), and [LEGAL_SOURCES.md](LEGAL_SOURCES.md) gives the source of every parameter and says which are UNVERIFIED.
