# shiftproof

A deterministic, code-scored eval harness for LLM shift-scheduling agents.

## Status

Early development. The domain types, dated Great Britain working-time parameters with their sources, a small command line and one rule, daily rest, exist. Some parameters are marked UNVERIFIED, see [LEGAL_SOURCES.md](LEGAL_SOURCES.md). What the rule assumes and leaves out is in [ASSUMPTIONS.md](ASSUMPTIONS.md). The rule can be called from Python, but no command runs it on a rota yet. There are no agents, generators or scoring.

## What and why

A language model can write a rota that reads well and still breaks a working-time limit. Asking another model to judge it gives a verdict that is hard to reproduce or audit. shiftproof separates the two jobs: an agent only proposes a rota as validated JSON, and plain code does all of the checking and arithmetic.

Great Britain comes first. Ireland is to follow as a configuration-only addition. US law is out of scope.

## Quickstart

You need uv. From a checkout of this repository:

```sh
uv sync
uv run shiftproof --version
uv run shiftproof info
uv run pytest
```

The other checks that CI runs:

```sh
uv run ruff check
uv run ruff format --check
uv run mypy
```

To run linting, formatting and type checks on each commit:

```sh
uv run pre-commit install
```

Development uses Python 3.15, which uv downloads if it is missing. The package supports 3.11 and later.

## Design principles

- The agent proposes and code scores. No model judges compliance.
- A rota is validated before anything reads it.
- Findings sort the same way whatever order rules produce them in.
- The core and its tests need no network and no API key once dependencies are installed.
- Model access is an optional extra (`eval`, using Inspect AI) for hosted or local models from any provider. The core package never imports it. Nothing uses it yet.

See [docs/DESIGN.md](docs/DESIGN.md) and [docs/DECISIONS.md](docs/DECISIONS.md).

## Limitations

To be written as rules are added.

## Not legal advice

shiftproof is a toy harness for evaluating agents. It is not legal advice and must not be used to decide whether a real rota is lawful.

## License

MIT. See [LICENSE](LICENSE).
