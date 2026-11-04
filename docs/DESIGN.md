# Design

A language model gets one job in shiftproof, which is to write a rota. Everything after that is code. So far there are types for rotas and findings, dated parameters for Great Britain with their sources, two rules (daily rest and breaks) and a small command line. Agents, generators and scoring are planned, and nothing in the repository calls a model yet.

## The model proposes and code decides

I kept models out of the judging because a model's verdict is hard to reproduce or audit. Every check and all arithmetic are plain deterministic code and no model scores compliance, so a result can be reproduced and traced to the rule that produced it.

A model is only ever asked for a rota. Its answer is validated as JSON against typed Pydantic models, and an answer that does not validate never reaches a rule. Validation already catches some bad rotas. It rejects overlapping shifts for one person, for example, and a shift for someone the rota does not list as an employee.

The same rota and configuration must give the same findings. A rota cannot change after validation, so no rule can alter what the next one reads. Findings have a total sort order, so once sorted they come out the same whatever order the rules ran in.

## Time and business dates

I pin each shift time to a fixed UTC offset, because Python subtracts two times in the same named zone by wall clock. Take a rest in London from 22:00 on 28 March 2026 to 09:00 the next morning. The clocks went forward that night, so the wall clock says 11 hours and the worker had 10. With fixed offsets a duration is real elapsed time even across a clock change, and the daily rest rule counts that night as 10 hours.

The rota does name a time zone, which is used only to decide what day a shift belongs to. A shift has one business date, the local date in the rota's time zone on which it starts. A shift from 20:00 to 04:00 belongs to the day it began, and the worker's age is taken on that day too.

## Rules and jurisdictions

A rule has the method and a jurisdiction has the numbers. The daily rest rule knows how to find the longest free stretch in the 24 hours from each shift start. It does not know that an adult needs 11 hours and a young worker 12, or at what age one becomes the other. Those figures come from `gb.yaml`, where every entry has a start date, a status and a source. Loading the file for a date picks the latest entry of each kind that had started by then and leaves out any marked PLANNED.

A rule takes a rota and a jurisdiction's configuration and returns findings, and a decorator registers it. Each finding carries a citation and is either a VIOLATION or a NEEDS_REVIEW. It is a NEEDS_REVIEW if any entry it relies on is UNVERIFIED, which today happens with every finding for a 16-year-old ([decision 38](DECISIONS.md)). A rule can also ask for review because the rota leaves something open, as breaks does when a young worker's breaks are long enough only when added together.

The breaks rule adds up an employee's working time for a day and compares their longest single break with what that much work requires. An adult who works 09:00 to 16:30 with no break gets a VIOLATION that says `7h30m of working time, longest break 0m, 20m required`.

Great Britain comes first. Adding Ireland should take configuration alone, so anything that differs between the two belongs in configuration and stays out of rule code. Breaks are an example. Great Britain sets one threshold for each age group, but the file holds a list, because Irish law sets two. US law is out of scope.

On the command line, `shiftproof config` prints the entries that apply on a date. `shiftproof info` prints the version and the number of registered rules, and `--version` prints the version alone. No command runs a rule on a rota yet.

## The optional model layer

This layer is planned. Model access will be an optional extra built on Inspect AI, usable with hosted and local models from any provider, including small ones. `pyproject.toml` declares the extra as `eval`, and nothing uses it yet. The code that calls a model will live in `shiftproof.runner`, the only package allowed to import `inspect_ai`. A test already fails if any other module imports it, so the core keeps running with no network and no API key.
