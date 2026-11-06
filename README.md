# shiftproof

An eval harness for LLM agents that write shift rotas, where deterministic Python does all of the checking and no model judges compliance.

Someone closes at 23:00 and opens at 07:00 the next day. That leaves 8 hours of rest, and daily rest for an adult has to be 11. A language model can write a rota that reads well and still has that gap in it, and asking another model to judge the rota gives a verdict that is hard to reproduce or audit.

Here the agent only proposes. It answers with a rota as JSON, the JSON is validated before anything reads it, and plain code does all of the checking and arithmetic. `uv run shiftproof check examples/rotas/close_then_open.json` judges the rota above and prints:

```text
VIOLATION e1 2026-11-02 daily_rest: longest rest in the 24 hours from a shift start is 8h00m, 11h required [Working Time Regulations 1998, reg. 10]
1 violation, 0 need review
```

## Where it stands

It is early. There are three rules, daily rest, breaks and weekly rest, and `shiftproof check` runs them on a rota in a JSON file. Six small rotas to try it on are in [examples/rotas](examples/rotas). A rota can declare the dates it covers and that an employee gets weekly rest over a fortnight, and `seven_days_straight.json` and `fortnight_off.json` show how. There are no agents, generators or scoring yet.

`check` exits 1 if it finds a violation and 2 if it cannot judge the file. `config` prints the Great Britain parameters for a date with the source and status of each. You need uv.

```sh
uv sync
uv run pytest
uv run shiftproof check examples/rotas/close_then_open.json
uv run shiftproof config GB --as-of 2026-06-01
```

Once the dependencies are installed, the package and its tests need no network and no API key.

## Limits

There are three rules so far and one jurisdiction, Great Britain. Ireland is meant to follow as configuration alone, and US law is out of scope. The minimum working age and the young worker hour caps are still UNVERIFIED, so a finding that relies on either one is marked NEEDS_REVIEW, and so is a week whose rest depends on days outside the rota, unless a declared period rules those days out (A20 and A21 in ASSUMPTIONS.md).

A finding can describe a lawful rota. The Regulations relax all three rules in some cases, which are not modelled because they depend on facts a rota does not hold (A10). A shift whose only break is paid is reported as having none, because the rota has no field for a paid break (A14). A night shift counts wholly toward the day it starts, although the Regulations define a day as midnight to midnight (A12).

A clean result can also hide a short night, because one long enough rest anywhere in the 24 hours from a shift start is enough (A7). GOV.UK and Acas describe 11 hours between working days, which would not allow that.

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
