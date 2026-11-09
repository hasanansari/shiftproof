# Design

A language model gets one job in shiftproof, which is to write a rota. Everything after that is code. So far there are types for rotas and findings, dated parameters for Great Britain with their sources, four rules (daily rest, breaks, weekly rest and young worker hours), a command that runs them on a rota, a generator for rotas that pass all of them, and cases with a known answer made from those rotas. Agents and scoring are planned, and nothing in the repository calls a model yet.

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

The weekly rest rule judges each Monday week in which someone starts a shift. An adult needs 24 hours of rest in the week and a young worker needs 48. A rest is measured whole even if it runs past Sunday midnight. An employer may also choose to give an adult 48 hours over two weeks, in one or two parts. The rota has to say so, and the week can then make up the 48 hours with the week before or the week after.

The law and the rota leave two things open, so each week is judged up to three times. The first reading takes the hours as configured and counts unknown time outside the rota as free. A week that fails it is a VIOLATION, because no reading the rule considers would pass. The second adds daily rest to an adult's hours, which turns 24 into 35, and the third counts only the time that the rota covers. A week that fails either of those is a NEEDS_REVIEW, and one that passes all three has no finding. Seven days in a row in a one-week rota fails the third, since the rest that starts on Sunday afternoon may go on into a Monday the rota does not show.

The young hours rule adds up a young worker's working time per business date and per Monday week, and compares the totals with 8 and 40 hours. A 17-year-old who works 08:00 to 18:30 with an hour's unpaid break gets a VIOLATION that says `9h30m of working time in a day, 8h allowed`. A day and its week can both be over, which gives two findings. Only shifts that start before the 18th birthday count, so an adult never gets one.

The rule leaves out what a rota cannot show. Regulation 5A adds hours worked for other employers, regulation 27A lifts the cap in some cases when no adult is available, and night work has limits of its own in regulation 6A. None of these is modelled (A9, A10 and A22 in [ASSUMPTIONS.md](../ASSUMPTIONS.md)).

Great Britain comes first. Adding Ireland should take configuration alone, so anything that differs between the two belongs in configuration and stays out of rule code. Breaks are an example. Great Britain sets one threshold for each age group, but the file holds a list, because Irish law sets two. US law is out of scope.

## What a rota can declare

A rota can say which dates it covers, and for each employee whether the employer chose rest over two weeks. Both are optional, and weekly rest is the only rule that reads them.

`period` has a start and an end date, and both belong to it. A shift that starts outside it makes the rota invalid, and `check` exits 2. Between the two dates the rota counts as complete, so a week that lies wholly inside is judged on what the period shows, and none of its time is unknown. `examples/rotas/seven_days_straight.json` declares its one week and gets a VIOLATION. Without the `period` line the same shifts get a NEEDS_REVIEW. A week that is only partly inside the period still has unknown days and is judged as described above ([decision 64](DECISIONS.md)).

`fortnightly_rest` on an employee adds the options over two weeks. In `examples/rotas/fortnight_off.json` an adult works seven evenings until midnight and then has a week off. The first week has no rest longer than 16 hours, so it passes with the flag and is a VIOLATION without it. The flag also adds a doubt, because a rota cannot say which two weeks belong together. A week of such an employee can be a VIOLATION only if the weeks on both sides of it are inside the period as well ([decision 65](DECISIONS.md)).

## Running the rules

`checker.py` runs every registered rule on a rota, once for each jurisdiction its employees name, and sorts the findings. That part is a pure function which is handed the parameters. A thin function around it picks the date and loads the configuration. I did not call the module `runner`, because `shiftproof.runner` is reserved for the model layer described below.

The parameters are those in force on the first business date in the rota, and that one date covers all of its days ([decision 47](DECISIONS.md)). It never comes from the system clock. A rota checked today and again next year gets the same result, unless the code or the configuration has changed in between. `--as-of` replaces the date, for example to judge an old rota under newer figures.

A jurisdiction without a configuration file stops the whole check. Ireland has none today, so if one employee in ten is listed under IE, the answer is an error that names IE, with no findings for the other nine. A partial result would be easy to mistake for a complete one. A rota with no shifts never gets that far. It has nothing to judge, so it has no findings and no configuration is loaded.

`shiftproof check` prints one finding per line, or the whole result as JSON with `--format json`. It exits 0 if there is no VIOLATION and 1 if there is one. A NEEDS_REVIEW alone is printed and exits 0, because it asks a person to decide and should not fail a pipeline. Exit code 2 means that the rota could not be judged, for example because a shift ends before it starts, and the reason goes to stderr.

`shiftproof config` shows the entries that apply in a jurisdiction on a date. `shiftproof info` shows the version and the number of registered rules, and `--version` shows the version alone.

## Generating rotas

`shiftproof generate` writes a rota on which no rule has a finding, and that includes NEEDS_REVIEW. An eval can ask an agent whether such a rota breaks the law and compare the reply with a known answer. Rotas with a known breach are made by changing clean ones, as the next section describes.

A rota follows from its `RotaSpec` alone, which holds a seed, the first Monday, the time zone and the number of weeks, employees and young workers. Each employee gets two or three days off in a row every week and one shift on each of the other days. The shift is drawn from nine patterns that start at 07:00, 10:00 or 14:00 and hold 4 to 9 hours of work, and a pattern is left out if it would start less than 13 hours after the last shift. Every draw is between patterns that are all allowed, so no rota is ever thrown away.

A generated rota is clean because the rules say so. The generator is only as good as the reading of the law behind them, and a mistake in that reading would be in both ([decision 72](DECISIONS.md)). The tests repeat the sums for gaps, days off and hours without calling a rule. That finds a slip in the code. It cannot find a misreading of the law.

Some things are left out on purpose. There are no night shifts, split shifts or fortnightly rest, and only one thing sits exactly at a legal limit, which is the 30 minute break of a young worker. The generator does not know how many people a day needs either, so a day can have nobody on it.

## Cases with a known answer

`shiftproof cases` writes a set of rotas and a key that says which findings each one has. A case is a rota and its answer, and the answer is every finding that `check_rota` returns for it, as rule, severity, employee and business date. A clean case has an empty answer. An agent may only be shown the `rotas/` directory.

Each case is a clean generated rota with one change, or with none. One fault per case keeps a later score readable, because an agent that finds one fault of two would be neither right nor wrong ([decision 82](DECISIONS.md)).

| Family | Change | clear | just_under | just_enough |
| --- | --- | --- | --- | --- |
| `daily_rest` | start a shift earlier | gap of 8h | 1 minute short | 11h, or 12h at 17 |
| `breaks` | shorten an unpaid break | no break | 1 minute short | 20 minutes |
| `young_hours` | end a 17-year-old's shift later | 8h45 of work | 8h01 | 8h |
| `weekly_rest` | fill both days off in a week | seven days in a row | | |

The margins ask different things of an agent. A clear breach shows whether it knows the rule at all, and one minute short shows whether it did the sums. A rota that is exactly on the limit is lawful and has a clean answer, which catches an agent that flags anything close to a line or at an odd time. For every clean rota that was not touched there are three of these and seven with a violation, so an agent that flags everything gets 21 of 33 cases right. A score has to be read against that.

A mutation works out its answer without calling a rule, and the checker is then run on the changed rota. If the checker reports the expected finding and one from another rule, the target is skipped and another is tried. A 17-year-old's 4 hour shift has no break, for example, so stretching it to 8h45 breaks two rules. If the rule that the change was aimed at gives a different answer, building stops with an error that shows both. Either the mutation or the rule is wrong then, and I want to see it ([decision 89](DECISIONS.md)).

The date in an answer follows the rule's own convention. A short gap before a Saturday shift is dated to Friday, because daily rest is judged over the 24 hours from the start of the shift before the gap. Weekly rest is dated to the Monday of the week.

The checker and the mutations share one reading of the law, as the generator does, so an answer is only as good as that reading. Some kinds of case do not exist yet. No answer is a NEEDS_REVIEW, no change is made to a 16-year-old, no rota has more than one fault, and there are no night shifts or split shifts.

## The optional model layer

This layer is planned. Model access will be an optional extra built on Inspect AI, usable with hosted and local models from any provider, including small ones. `pyproject.toml` declares the extra as `eval`, and nothing uses it yet. The code that calls a model will live in `shiftproof.runner`, the only package allowed to import `inspect_ai`. A test already fails if any other module imports it, so the core keeps running with no network and no API key.
