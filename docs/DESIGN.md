# Design

A language model gets one of three jobs in shiftproof, to say what is wrong with a rota, to find cover when somebody calls in sick or to fill a week of open slots. Code builds the task and judges the answer.

The checker runs four rules on a rota, under dated legal parameters with their sources. A generator writes rotas that pass all of the rules, and changing one in a known way gives a case with a known answer. Taking a shift out of one gives a sick call, and taking all of them out gives a week to fill. A runner puts these cases to a model, a scorer compares the answers with the key, and the answers of real runs can be kept and scored again. The runner has been tried on a few cases with a model on a local Ollama server, to see that the parts work together. Only the checker knows Ireland. The rest is Great Britain only.

[METHOD.md](METHOD.md) is about the numbers that come out. It says how the cases get their answers and how I looked for shortcuts in them.

## The model proposes and code decides

I kept models out of the judging because a model's verdict is hard to reproduce or audit. Every check and all arithmetic are plain deterministic code and no model scores compliance, so a result can be reproduced and traced to the rule that produced it.

A model is asked for claims about a rota, for one colleague and a break, or for an employee and a break for every slot of a week, and it never decides whether an answer is right. Its answer is validated as JSON against typed Pydantic models, and one that does not validate cannot pass. A rota is validated in the same way before a rule sees it, and that already catches some bad ones. Validation rejects overlapping shifts for one person, for example, and a shift for someone the rota does not list as an employee.

The same rota and configuration must give the same findings. A rota cannot change after validation, so no rule can alter what the next one reads. Findings have a total sort order, so once sorted they come out the same whatever order the rules ran in.

## Time and business dates

I pin each shift time to a fixed UTC offset, because Python subtracts two times in the same named zone by wall clock. Take a rest in London from 22:00 on 28 March 2026 to 09:00 the next morning. The clocks went forward that night, so the wall clock says 11 hours and the worker had 10. With fixed offsets a duration is real elapsed time even across a clock change, and the daily rest rule counts that night as 10 hours.

The rota does name a time zone, which is used only to decide what day a shift belongs to. A shift has one business date, the local date in the rota's time zone on which it starts. A shift from 20:00 to 04:00 belongs to the day it began, and the worker's age is taken on that day too.

## Rules and jurisdictions

A rule has the method and a jurisdiction has the numbers. The daily rest rule knows how to find the longest free stretch in the 24 hours from each shift start. It does not know that an adult needs 11 hours and a young worker 12, or at what age one becomes the other. Those figures come from `gb.yaml` or `ie.yaml`, where every entry has a start date, a status and a source. Loading the file for a date picks the latest entry of each kind that had started by then and leaves out any marked PLANNED.

A rule takes a rota and a jurisdiction's configuration and returns findings, and a decorator registers it. Each finding carries a citation and is either a VIOLATION or a NEEDS_REVIEW. It is a NEEDS_REVIEW if any entry it relies on is UNVERIFIED, which today happens with every finding for a 16-year-old in Great Britain ([decision 38](DECISIONS.md)). A rule can also ask for review because the rota leaves something open, as breaks does when a young worker's breaks are long enough only when added together.

The breaks rule adds up an employee's working time for a day and compares their longest single break with what that much work requires. An adult who works 09:00 to 16:30 with no break gets a VIOLATION that says `7h30m of working time, longest break 0m, 20m required`.

The weekly rest rule judges each week in which someone starts a shift. In Great Britain a week starts on Monday. An adult needs 24 hours of rest in the week and a young worker needs 48. A rest is measured whole even if it runs past Sunday midnight. An employer may also choose to give an adult 48 hours over two weeks, in one or two parts. The rota has to say so, and the week can then make up the 48 hours with the week before or the week after.

The law and the rota leave two things open, so each week is judged up to three times. The first reading takes the hours as configured and counts unknown time outside the rota as free. A week that fails it is a VIOLATION, because no reading the rule considers would pass. The second adds daily rest to an adult's hours, which turns 24 into 35, and the third counts only the time that the rota covers. A week that fails either of those is a NEEDS_REVIEW, and one that passes all three has no finding. Seven days in a row in a one-week rota fails the third, since the rest that starts on Sunday afternoon may go on into a Monday the rota does not show.

The young hours rule adds up a young worker's working time per business date and per week, and compares the totals with 8 and 40 hours. A 17-year-old who works 08:00 to 18:30 with an hour's unpaid break gets a VIOLATION that says `9h30m of working time in a day, 8h allowed`. A day and its week can both be over, which gives two findings. Only shifts that start before the 18th birthday count, so an adult never gets one.

The rule leaves out what a rota cannot show. Regulation 5A adds hours worked for other employers, regulation 27A lifts the cap in some cases when no adult is available, and night work has limits of its own in regulation 6A. None of these is modelled (A9, A10 and A22 in [ASSUMPTIONS.md](../ASSUMPTIONS.md)).

Anything that differs between two jurisdictions belongs in configuration and stays out of rule code. US law is out of scope.

## What Ireland took

The plan was that Ireland would need a configuration file and no code. The file carries every number, down to the second threshold for breaks that the format had been built for. With the file alone the checker ran, and it judged daily rest and the 8 hours a day correctly at once. Other parts of Irish law differ in ways that no number says, and there the rules had the British answer written into them.

Breaks had two such answers. A young worker's breaks could add up and an adult's could not, as in regulation 12. Ireland is close to the reverse. An adult's 30 minutes "may include" the 15 that are due earlier, and a young worker needs 30 consecutive minutes ([decision 169](DECISIONS.md)). The rule also added up the whole day, where the Irish Acts speak of a period of work. An adult who works from 09:00 to 14:00 without a break and comes back at 18:00 for four hours passed. They now get a NEEDS_REVIEW that says `5h00m of working time in one stretch, longest break 0m, 15m required` ([decision 170](DECISIONS.md)).

Weeks were the largest change. The rules knew only weeks that start on Monday, and the Irish Acts name no day. For weekly rest the rule now tries all seven. Nine days in a row from 09:00 to 17:00 need review, because it depends on the first day of the week whether they are lawful. After fifteen no first day helps, and the finding is a VIOLATION ([decision 172](DECISIONS.md)). For a young worker's hours the Act itself defines a week as any seven days in a row, so more than 40 hours in any of them is a VIOLATION ([decision 175](DECISIONS.md)).

The other two are small. A young worker's two days off may be apart if consecutive days are not practicable, so an option for weekly rest can be marked as in doubt ([decision 171](DECISIONS.md)). And Ireland has adults and young workers in two Acts, so an entry can cite a source for each ([decision 168](DECISIONS.md)).

Each of these is a field in the configuration, and leaving it out gives the British behaviour. `gb.yaml` did not change, and neither did any stored British result. `shiftproof config GB` prints the new fields with the values that used to be in the code. No rule knows which country it is judging. A test searches the rules and the modules they use for the name of a country and fails if it finds one.

Another test takes clean British rotas and puts everybody under Irish law. Four kinds of finding appear, for an adult's breaks, for weekly rest of adults and of young workers, and for the 40 hours. All four are differences described above, and the test fails if another kind turns up or one of them stays away.

Some Irish rules are not checked, such as the Sunday that weekly rest has to include (A24 in [ASSUMPTIONS.md](../ASSUMPTIONS.md)), and rest in lieu is accepted in the wrong order (A30). The generator, all three suites, the baselines and the prompts still know one country. An Irish suite would need the limits in `cases/limits.py` and the text of the prompts a second time, and that has not been written.

## What a rota can declare

A rota can say which dates it covers, and for each employee whether the employer chose rest over two weeks. Both are optional, and weekly rest is the only rule that reads them.

`period` has a start and an end date, and both belong to it. A shift that starts outside it makes the rota invalid, and `check` exits 2. Between the two dates the rota counts as complete, so a week that lies wholly inside is judged on what the period shows, and none of its time is unknown. `examples/rotas/seven_days_straight.json` declares its one week and gets a VIOLATION. Without the `period` line the same shifts get a NEEDS_REVIEW. A week that is only partly inside the period still has unknown days and is judged as described above ([decision 64](DECISIONS.md)).

`fortnightly_rest` on an employee adds the options over two weeks. In `examples/rotas/fortnight_off.json` an adult works seven evenings until midnight and then has a week off. The first week has no rest longer than 16 hours, so it passes with the flag and is a VIOLATION without it. The flag also adds a doubt, because a rota cannot say which two weeks belong together. A week of such an employee can be a VIOLATION only if the weeks on both sides of it are inside the period as well ([decision 65](DECISIONS.md)).

## Running the rules

`checker.py` runs every registered rule on a rota, once for each jurisdiction its employees name, and sorts the findings. That part is a pure function which is handed the parameters. A thin function around it picks the date and loads the configuration. I did not call the module `runner`, because `shiftproof.runner` is the model layer described below.

The parameters are those in force on the first business date in the rota, and that one date covers all of its days ([decision 47](DECISIONS.md)). It never comes from the system clock. A rota checked today and again next year gets the same result, unless the code or the configuration has changed in between. `--as-of` replaces the date, for example to judge an old rota under newer figures.

A jurisdiction without a configuration file stops the whole check. Northern Ireland has none, so if one employee in ten is listed under NI, the answer is an error that names NI, with no findings for the other nine. A partial result would be easy to mistake for a complete one. A rota with no shifts never gets that far. It has nothing to judge, so it has no findings and no configuration is loaded.

`shiftproof check` prints one finding per line, or the whole result as JSON with `--format json`. It exits 0 if there is no VIOLATION and 1 if there is one. A NEEDS_REVIEW alone is printed and exits 0, because it asks a person to decide and should not fail a pipeline. Exit code 2 means that the rota could not be judged, for example because a shift ends before it starts, and the reason goes to stderr.

`shiftproof config` shows the entries that apply in a jurisdiction on a date. `shiftproof info` shows the version and the number of registered rules, and `--version` shows the version alone.

## Generating rotas

`shiftproof generate` writes a rota on which no rule has a finding, and that includes NEEDS_REVIEW. An eval can ask an agent whether such a rota breaks the law and compare the reply with a known answer. Rotas with a known breach are made by changing clean ones, as the next section describes.

A rota follows from its `RotaSpec` alone, which holds a seed, the first Monday, the time zone and the number of weeks, employees and young workers. An adult works four to six days a week and a young worker four or five, with the days off in a row and one shift on each of the other days. Every shift is drawn to the minute between 06:00 and 22:00, with 3 to 9h30 of work for an adult and 3 to 8 hours for a young worker.

What the law asks for is built in before anything is drawn. A shift can start only once the rest after the last one is over, so the generator takes the earliest start that is allowed and adds a slack to it. The break is the minimum plus a slack too, and a young worker's day is 8 hours minus a slack. No rota is ever thrown away.

A slack of zero is a normal draw. About one gap in ten is exactly 11 hours, or 12 for a young worker. One in ten of the breaks that are due is exactly long enough, and one in ten of a young worker's days has exactly 8 hours. The first version kept shifts at least 13 hours apart on a grid of half hours, and then every shift near a limit or off the grid had to be a changed one ([decision 106](DECISIONS.md)).

A generated rota is clean because the rules say so. The generator is only as good as the reading of the law behind them, and a mistake in that reading would be in both ([decision 72](DECISIONS.md)). The tests repeat the sums for gaps, days off and hours without calling a rule. That finds a slip in the code. It cannot find a misreading of the law.

Some things are left out on purpose. There are no night shifts, split shifts or fortnightly rest, and no adult works more than 48 hours a week, which no rule here checks ([decision 111](DECISIONS.md)). The generator does not know how many people a day needs either, so a day can have nobody on it. Nor do its shifts look planned. One from 08:37 to 12:45 is ordinary.

## Cases with a known answer

`shiftproof cases` writes a set of rotas and a key that says which findings each one has. A case is a rota and its answer, and the answer is every finding that `check_rota` returns for it, as rule, severity, employee and business date. A clean case has an empty answer. An agent may only be shown the `rotas/` directory.

Each case is a clean generated rota with one change, or with none. One fault per case keeps a later score readable, because an agent that finds one fault of two would be neither right nor wrong ([decision 82](DECISIONS.md)).

| Family | Change | clear | just_under | just_enough | plenty |
| --- | --- | --- | --- | --- | --- |
| `daily_rest` | start a shift earlier | 1h to 4h short | 1 minute short | 11h, or 12h at 17 | |
| `breaks` | swap the breaks of two shifts | 5 minutes short to none | 1 minute short | 20 minutes, or 30 at 17 | |
| `young_hours` | end a 17-year-old's shift later | 8h15 to 9h30 of work | 8h01 | 8h | |
| `weekly_rest` | fill both days off in a week | seven days in a row | | | seven days next to 48h off |

The margins ask different things of an agent. A clear breach shows whether it knows the rule at all, and one minute short shows whether it did the sums. A rota that is exactly on the limit is lawful and has a clean answer, which catches an agent that flags anything close to a line. How far a clear case goes past the limit is drawn, because a fixed number would give it away ([decision 110](DECISIONS.md)). For every clean rota that was not touched there are seven with a violation and three that were changed and stay lawful, so an agent that flags everything gets 21 of 33 cases right. A score has to be read against that.

A week of seven working days can be lawful too, if a long rest comes right before or after it. Those cases have the margin `plenty`. On average they take the place of a case at a limit in four of seven copies, so that such a week is as common among the lawful cases as among the violations ([decision 223](DECISIONS.md)). In about a quarter of them an adult works more than 48 hours that week, which no rule here checks ([decision 111](DECISIONS.md)).

A changed rota should not stand out by its numbers. To make a break too short, the mutation therefore swaps it with a shorter one from a shift where the longer one fits, and the rota has the same breaks as before ([decision 224](DECISIONS.md)). A lawful case starts from a rota that one of the violations would have fitted as well ([decision 225](DECISIONS.md)).

A mutation works out its answer without calling a rule, and the checker is then run on the changed rota. If the checker reports the expected finding and one from another rule, the target is skipped and another is tried. A 17-year-old's 4 hour shift may have no break, for example, and stretching it to 9 hours then breaks two rules. If the rule that the change was aimed at gives a different answer, building stops with an error that shows both. Either the mutation or the rule is wrong then, and I want to see it ([decision 89](DECISIONS.md)).

The date in an answer follows the rule's own convention. A short gap before a Saturday shift is dated to Friday, because daily rest is judged over the 24 hours from the start of the shift before the gap. Weekly rest is dated to the Monday of the week.

The checker and the mutations share one reading of the law, as the generator does, so an answer is only as good as that reading. Some kinds of case do not exist yet. No answer is a NEEDS_REVIEW, no change is made to a 16-year-old, no rota has more than one fault, and there are no night shifts or split shifts.

## Scoring

`shiftproof score` compares a file of answers with the key. An answer names the violations in a rota, each as a rule, an employee and a business date, and an empty list says that the rota is clean. The scorer does not know where the file came from, so a model, a baseline and a file written by hand are treated alike. A file with one run of two cases looks like this:

```json
{"runs": [{"cases": {
  "case-001": {"claims": []},
  "case-002": {"claims": [
    {"rule_id": "breaks", "employee_id": "e03", "business_date": "2026-11-05", "explanation": "7 hours without a break"}
  ]}
}}]}
```

The explanation is optional. It is shown with a failed case and never scored.

Each case is scored at three levels. The verdict is right if the agent claims something exactly when there is something to find. The case is located if the rules and employees are the ones in the key, and it is exact if the dates are too. A case passes only when it is exact, because an answer that names the wrong day still sends someone looking. Daily rest makes this strict, since the finding is dated to the shift before the short gap. If many cases are located and not exact, the agent found the problem and named another day, which may only be the convention ([decision 93](DECISIONS.md)).

A failed case has one kind. It is `missed` if the agent claimed nothing, and a `false alarm` if it claimed something about a clean rota. `extra claims` holds the right answer and more, `wrong date` has the right rule and employee, and `wrong place` has neither together. `no answer` means that the entry was missing or could not be read. That costs the agent one case and never the run.

The false positive rate has a line of its own. I count a false violation as worse than a missed one, and in a set where most cases have a violation a good verdict rate can hide many of them. `flag_all` below is right more often than not and flags every clean rota.

A set of 33 cases gives wide intervals. `flag_all` is right on 64 percent of them, and the 95 percent interval runs from 47 to 78. With 30 copies, or 330 cases, the same rate would have 58 to 69. Repeating a run does not narrow it, because the interval counts cases and not attempts ([decision 98](DECISIONS.md)). What several runs do show is pass^k, the chance that an agent gets one case right k times in a row. An agent that passes a case in two runs out of three has a pass^1 of 67 percent, a pass^2 of 33 and a pass^3 of 0.

`shiftproof baselines` runs three methods that know no rules through the same scorer. `null` claims nothing, `flag_all` claims everything, and `random` guesses in five runs. An agent has to beat them before its score means anything.

The other rows are probes. A probe looks at the surface of a rota, such as times, lengths, breaks and the number of shifts, and compares no gap, age or limit. If one of them gets clearly more verdicts right than `flag_all`, the set gives itself away and a good score says little about an agent. The first set did. These are mean verdict rates over 50 seeds with three copies each, and [probe_means.py](../experiments/probe_means.py) measures the right column:

| Method | Before | Now |
| --- | --- | --- |
| `null` | 36.4% | 36.4% |
| `flag_all` | 63.6% | 63.6% |
| `random` | 49.1% | 50.5% |
| `off_template` | 73.0% | dropped |
| `odd_details` | 97.8% | 63.6% |
| `long_shifts` | | 51.5% |
| `odd_breaks` | | 46.1% |
| `late_ends` | | 43.3% |
| `many_shifts` | | 49.0% |
| `one_rule` | | 58.4% |
| `seven_days` | | 40.0% |

`odd_details` looks for times off the half hour, unusual breaks, a start at 06:00 and a longer shift without a break. All of these are now common in clean rotas, so it flags every case and does as well as `flag_all`. A test fails if any probe gets more than 5 points ahead again, or flags violations and lawful cases at rates more than 10 points apart ([decision 114](DECISIONS.md)).

`seven_days` used to find every weekly rest case and nothing else, because no lawful rota had seven working days in a week. Now it flags about as many lawful cases as violations, 15 percent and 14.

Boosted stumps that are trained on the answers found weaker tells than the probes did, in the number of shifts and in the breaks. After the changes above they rank a violation higher than a lawful case about as often as chance would ([METHOD.md](METHOD.md#looking-for-tells)). Tells are removed only as far as the probes and the stumps can find them. A program that is trained on enough answers can also learn a rule from the surface, for example that a long shift with a short break is always a violation ([decision 116](DECISIONS.md)).

## Asking a model

`shiftproof run` asks a model to find the violations in every rota of a set, a task I call Suite A. It needs the optional extra `eval`, which installs Inspect AI.

Inspect passes the text to the provider, repeats requests that fail, runs several samples at once and writes a log. Version 0.3.287 starts with 20 requests at once and goes up to 100 as long as the provider keeps up. A local server that answers one request at a time makes the others wait. In a run of 11 rotas six requests had waited for ten minutes, were given up and were sent again, which cost time and lost no answer. The times in the log include such waiting. With `--max-connections 1` a case starts when the one before it is finished, attempts and all, and its time is its own ([decision 233](DECISIONS.md)). The name after `--model` goes to it unchanged, so there is no list of models in shiftproof and no code for a provider. Everything that decides something is in the core. It builds the text from the configuration, reads the reply, compares the claims with the key and writes the report.

A run goes in one direction. The rotas become samples that hold the task text and one rota each. When the last reply is in, the log is turned into `answers.json`, and only then is the key read. The report comes from `answers.json` and is the one that `shiftproof score` prints for it. The verdicts are also added to the log, so `inspect view` shows the same passes and failures ([decisions 117 and 118](DECISIONS.md)). `shiftproof export` makes the answers file again from a log, without calling the model.

With `--dry-run` a run stops before the first request and says how large it would be. The texts are built by the code of a real run, so their number and length are right. The tokens are estimated from the characters. In Suites B and C a model can answer again, and how often it will is not known beforehand. The dry run therefore gives two ends, one where every case passes at once and one where every case uses every attempt. The sum is done in `shiftproof.dry_run`, which gets finished texts and a few numbers and knows neither the files of a suite nor the command line ([decisions 214 to 217](DECISIONS.md#announcing-a-run)).

An answer can be as long as the provider allows. On my machine I stopped a reasoning model after 40 minutes on one case of Suite B, and it had not answered. `--max-tokens` ends each answer at a number of tokens, and every attempt gets the whole number. A cut answer is read as strictly as any other, so half a JSON object is `no answer`. The log gives `max_tokens` as the reason why such a reply stopped ([decision 231](DECISIONS.md)).

`--reasoning-effort`, `--temperature` and `--sampling-seed` go to the model in the same way, and the four together are the settings of a run. One model at low effort and the same model at high effort are two different things to measure, so the settings are in the answers file, in every report and comparison, in the name of a stored result and in its row of the table. They say what was asked. A provider can drop a setting without an error, and then the file still names it ([decision 232](DECISIONS.md)).

The answers file has the format shown above, with two optional parts that a run fills in. `meta` says where the answers come from, and `tokens` counts what each run used:

```json
{"meta": {"model": "mockllm/model", "prompt_version": "v2", "rules": "given", "epochs": 1, "cases": 1},
 "runs": [{"tokens": {"input": 4812, "output": 33}, "cases": {
   "case-001": "Default output from mockllm/model"
}}]}
```

`meta` has three more entries. `settings` holds those that were given, for example `{"max_tokens": 20000, "reasoning_effort": "low"}`, and is empty if none were. `max_connections` is the limit on requests at once, or `null`. `set` is a fingerprint of the rotas in the set ([below](#which-set-the-answers-belong-to)).

The entry above is a reply that could not be read, kept as text. A reply is an answer if all of it is one JSON object, or one fenced block that holds one. Any other text around it makes the case `no answer`, even if a person could see what the model meant. The report counts those cases apart, so a low score shows whether the model misjudged the rotas or ignored the format ([decision 119](DECISIONS.md)).

The task text comes in two modes. With `--rules given` it states the four rules with their numbers and says how to read them, for example that exactly 11 hours of rest is lawful. That tests whether a model can apply a rule to a rota. With `--rules unspecified` it only names the rules and the Working Time Regulations 1998, which also tests whether the model knows them. That text does not say that a rest over Sunday midnight counts for both weeks, and the answer to about one case in 25 depends on it ([decision 121](DECISIONS.md)). Both modes say which date to report for each rule and how to answer ([decisions 120 to 122](DECISIONS.md)).

Every shift and slot in the data has the weekday of its start, as in `"day": "Monday"`, and so have both ends of the period. Version 1 of the prompts gave the dates alone. `gpt-oss:20b` then took 31 October 2026, a Saturday, for a Monday while it reasoned about a case of Suite A. Where a week begins matters for two of the four rules, and the suites are not meant to test whether a model knows the calendar. Version 2 adds the weekdays in all three suites and keeps the instructions word for word ([decision 234](DECISIONS.md)).

Suite A has narrow limits. Every rota has one fault or none, so it does not show whether a model finds a second one. Nobody works twice in a day, and the text describes daily rest in a way that only fits such rotas ([decision 123](DECISIONS.md)). No rota crosses a clock change, so the offsets are there to read and never change. No employee has fortnightly rest, and the text does not mention it. The rota is always JSON, and a model might do better or worse with a table. The suite asks only for violations in a finished rota and says nothing about whether a model could write a lawful one.

## Covering a sick call

In Suite B an employee calls in sick, and a colleague has to take the shift. A wrong choice breaks a rule in the next version of the rota, and sometimes no choice is lawful.

A case is a clean generated rota with one shift taken out. An agent sees the rota without that shift, the id of the sick employee, and the start and end of the vacancy. It answers with a colleague and the length of the unpaid break, or with `null` if nobody can take the shift lawfully:

```json
{"cover": {"employee_id": "e02", "unpaid_break_minutes": 30}, "explanation": "26 minutes would do"}
```

The colleague works exactly the hours of the vacancy, and nothing else in the rota changes ([decision 132](DECISIONS.md)). The explanation is optional and never scored.

The break is part of the answer because it can decide the case. In `cover-009` of the set in the README, `e02` is 17 and has already worked 4h17 when the vacancy starts at 15:46. It lasts 4h09. With a break of 26 minutes the day has exactly 8 hours of work, and with 25 it breaks the rule on young workers' hours.

A cover is lawful if `check_rota` finds nothing in the rota with the cover in it. A NEEDS_REVIEW counts as a finding too, since a rota that needs a person to decide is not a clean one ([decision 134](DECISIONS.md)).

The solver tries every colleague with every break from 0 to 60 minutes and runs the checker on each result. The rest of the project keeps the answer to a case apart from the rules that check it. Here the checker defines the answer, so the solver may use it, and the key is what it found. The cost is that a mistake in a rule would be in the key as well ([decision 135](DECISIONS.md)).

The key lists who can cover and with which breaks. For everybody else it gives the rules that fire with the break that leaves the fewest findings, or says that they are at work already. If an agent picks someone who is blocked, that shows which rule it missed.

A set has as many cases with nobody who can cover as with one, with two or three, and with four or more. In the first of these buckets the right answer is `null`. An agent that never refuses fails at least a quarter of the cases, and one that always refuses fails the other three quarters ([decision 136](DECISIONS.md)).

A case passes if the cover is lawful, whoever was chosen, or if the answer is `null` and nobody could. A failed case has one kind:

| Kind | What the agent did |
| --- | --- |
| `unlawful cover` | chose a colleague and a break that leave a finding |
| `overlap` | chose a colleague who is already at work |
| `sick employee chosen` | gave the shift back to the person who is sick |
| `unknown employee` | chose an id that is not in the rota |
| `wrong refusal` | said `null` although somebody could |
| `no answer` | gave nothing, or something that could not be read |

The report puts the unlawful cover rate on a line of its own, for the same reason that Suite A does this with false positives. I count a cover that breaks a rule as worse than a shift left open. The wrong refusal rate is on the next line, because refusing more often is the easy way to a low first number. The report also says how many of the unlawful covers only need review and how many were impossible, which means that nobody could have covered ([decision 139](DECISIONS.md)).

`shiftproof cover baselines` runs the methods that need no model. These are mean pass rates over 40 seeds with three copies each:

| Method | Passed |
| --- | --- |
| `refuse_all` | 25.0% |
| `random_cover` | 27.3% |
| `first_free` | 52.5% |
| `least_loaded` | 66.2% |
| `short_vacancy` | 52.1% |
| `solver` | 100% |

`least_loaded` knows no rule and passes two cases in three, so an agent has to do clearly better than that. `short_vacancy` is a probe. It refuses long vacancies without looking at anyone, and it does no better than `first_free`, which it falls back on. The solver is in the table as a test of the key and of the case files ([decisions 140 and 141](DECISIONS.md)).

Several things are left out. No other shift can be moved, and the vacancy cannot be split or covered in part. There is one vacancy in a case, so nobody is sick for several days. No case has NEEDS_REVIEW as its right answer. A lawful cover can also be a second shift on the same day, or take an adult past 48 hours in a week, which no rule here checks ([decision 143](DECISIONS.md)).

## Asking a model for cover

`shiftproof cover run` puts the sick calls of a set to a model. The text, the log, the answers file and the late reading of the key are as in Suite A. What is new is a loop. The model answers, the core checks the answer, and if something is wrong the model reads what it is and answers again. `--attempts` limits the number of answers, and the default is three ([decisions 145 and 151](DECISIONS.md)).

A case ends with a lawful cover, with a refusal or with the last attempt. Any other answer is followed by a message like this one, for a choice of `e06` with a break of 10 minutes:

```text
Your answer was checked. This is the result:

NEEDS_REVIEW e06 2026-11-09 weekly_rest: longest rest in the week of 2026-11-09 is 28h28m, 35h required [Working Time Regulations 1998, reg. 11]
VIOLATION e06 2026-11-14 breaks: 7h34m of working time, longest break 10m, 20m required [Working Time Regulations 1998, reg. 12]
1 violation, 1 needs review

Answer again with one JSON object of the same form and nothing else.
```

The findings are what `shiftproof check` prints for the rota with this cover in it. If the answer cannot be put into the rota, one line gives the reason, such as `'e01' already has a shift that overlaps the open shift`. A reply that cannot be read gets the same reason that the report would show.

The message is about the model's own answer and nothing else. Who else could cover, how many could and whether anybody can are the answer to the case, and with a hint about any of them the model would no longer be the one who finds it ([decision 147](DECISIONS.md)). For the same reason a refusal is never challenged. If the loop asked again after a wrong one, the question itself would say that somebody can cover. A model that gives up too soon therefore fails the case, and the wrong refusal rate shows how often that happens ([decision 146](DECISIONS.md)).

The loop measures whether a model can use a checker, which is a different skill from knowing the rules. Take a method that knows no rule and names a colleague at random, always with an hour's break. On 480 cases it would pass 27 percent with one answer. With three answers and another name each time it would pass 55 percent, and all it takes from the messages is that a name was wrong. If it draws every name anew and may repeat one, that is 50 percent ([random_cover.py](../experiments/random_cover.py)). A high final rate therefore does not show that a model understands daily rest.

So the report gives both rates and the number of cases that were repaired in between. The first attempt gets the same prompt as a run with `--attempts 1`. The other rates and the kinds of failure are those of the final answers, and a failed case is printed with every attempt, so one can read what the model did with a message ([decision 149](DECISIONS.md)). With `--rules unspecified` the first rate is also the only one that shows knowledge of the law, because a finding names the limit that was missed.

Every attempt sends the whole conversation again, with the rota in it, so three attempts cost more than three times the input of one. The token counts include all of them, and the tokens per passing case show what the repairs cost ([decision 150](DECISIONS.md)).

## Filling a week

In Suite C an agent fills a whole week. It gets four to eight employees who have no shifts yet and a list of slots, each with an id, a start and an end. It answers with an employee and an unpaid break for every slot:

```json
{"assignments": [{"slot": "s01", "employee_id": "e03", "unpaid_break_minutes": 30}], "explanation": "e01 needs the rest"}
```

The answer makes a rota with one shift for each slot, at exactly the times of the slot. This is much less than scheduling. No slot can be moved, split or added, and the brief says nothing about who is available, what anyone prefers or how many people a day needs ([decision 189](DECISIONS.md)).

Every week can be filled. A case starts as a clean generated rota, and the builder takes its shifts away and keeps them in the key as the reference. It runs the checker on the reference and stops if there is a finding. The reference is one lawful answer of many, and no score compares an answer with it ([decision 196](DECISIONS.md)).

A case passes if every slot is filled once, no employee has two slots that overlap, and `check_rota` finds nothing. A failed case has the first of these kinds that applies:

| Kind | What the agent did |
| --- | --- |
| `no answer` | gave nothing, or something that could not be read |
| `unknown slot` | named a slot that is not in the brief |
| `slot assigned twice` | gave a slot to two employees, or twice to one |
| `unknown employee` | chose an id that is not in the brief |
| `overlap` | gave one employee two slots at the same time |
| `incomplete` | left a slot out |
| `unlawful` | filled everything, and the checker finds something |

One malformed assignment makes the whole answer `no answer`. The rest of a roster cannot be judged without it, since the shift it stands for could break a rule for somebody ([decision 191](DECISIONS.md)). In every other case the part of the answer that can be put into a rota is checked, and the report lists all findings.

Next to the pass rate the report has the share of lawful answers and the mean coverage, which is the share of slots with an assignment that can be used. Either number is easy to get without the other. Leaving the whole week empty is lawful, and giving every slot to the first person who is free covers all of it. An agent that leaves one slot empty and one that breaks a rule both fail the case, and only these two numbers show which of the two it does ([decision 190](DECISIONS.md)).

`greedy_checked` is the strongest method without a model. It goes through the slots in order and gives each to the first employee whose own shifts stay lawful with it, with the shortest break that works. It does not look ahead. In `roster-004` of the set in the README it fills 20 of 21 slots, and `s19` on Sunday from 11:58 to 20:08 stays empty. When the method gets there, `e04` is at work. With `s19` the longest rest of `e01` would be 24h17m, and an adult with less than 35 hours needs review. The other two are 17, need 48 hours and would have 44h36m and 47h18m. In the reference `e01` works `s19`, because other people had some of the earlier slots. Of the 341 slots that the method left empty in 360 cases, 334 are on a Saturday or a Sunday.

A week is `loose`, `normal` or `tight` by its number of slots for each employee, with cuts at 4.75 and 5.25. The bands should mean that a fuller week is harder to fill, and I used `greedy_checked` to see whether they do. Over 20 seeds with three copies its mean coverage is 98.0 percent for loose weeks, 96.8 for normal and 94.8 for tight ones. I repeated that with 19 other groups of 20 seeds, and the order was the same in all of them ([decision 194](DECISIONS.md)).

Over 40 seeds with three copies each, which is 360 cases, the methods did this:

| Method | Passed | Loose | Normal | Tight | Coverage |
| --- | --- | --- | --- | --- | --- |
| `empty` | 0% | 0% | 0% | 0% | 0% |
| `random_assign` | 0% | 0% | 0% | 0% | 60.0% |
| `first_free` | 0% | 0% | 0% | 0% | 100% |
| `greedy_checked` | 41.7% | 59.2% | 39.2% | 26.7% | 96.5% |
| `round_robin` | 2.5% | 6.7% | 0.8% | 0% | 100% |
| `by_weekday` | 0% | 0% | 0% | 0% | 4.1% |
| `reference` | 100% | 100% | 100% | 100% | 100% |

`round_robin` and `by_weekday` are probes. They follow the order of the slots and the days and look at nothing else, so they would pass if that order gave the reference away. `round_robin` passes 9 of the 360 cases. Taking turns spreads the work evenly, which is sometimes enough in a loose week. The builder shuffles the employees and the slots that start together, because the generator puts its 17-year-olds first ([decisions 197 and 199](DECISIONS.md)).

`greedy_checked` asks the checker about 200 times for one case. Every rule reads the shifts of one employee at a time, so whether `e03` can take one more slot does not depend on what the others do, and only the shifts of `e03` are checked. That takes 0.09 ms, and the whole rota takes 0.82 ms. Two things do come from the whole rota. The first is the date that decides which parameters apply, and it is passed on. The second is the time that the rota covers if it declares no period, which is why `check_employee` refuses such a rota. A test compares it with the whole check on 200 random rosters. The scorer needs the findings of everybody and runs the whole check ([decision 198](DECISIONS.md)).

A pass says that the week is full and that the checker found nothing. No rule counts an adult's hours in a week. The reference stays within 48, and an answer need not. `greedy_checked` gives an adult more than 48 hours in 119 of the 360 cases, up to 57.9, and 65 of its 150 passes are among them ([decision 202](DECISIONS.md)).

## Asking a model to fill a week

`shiftproof roster run` puts the weeks of a set to a model, in the loop of Suite B. The model answers, the core checks the answer, and if it does not pass the model reads why and answers again. There are three attempts unless `--attempts` says otherwise. Suite C brings its own text and its own check, and the loop around them is the same code ([decision 209](DECISIONS.md)).

The text states the rules as Suite B does, then lists the employees and the slots and asks for an entry for every slot. It also says that a lawful assignment of every slot exists. That is true of every week in this suite, and a model that was not told could leave a hard slot empty and be right to wonder whether anybody can work it ([decision 204](DECISIONS.md)).

An answer that does not pass is followed by a message like this one:

```text
Your answer was checked. This is the result:

e03 has s20 and s21, which overlap
slots left empty: s19
VIOLATION e01 2026-11-02 breaks: 8h18m of working time, longest break 10m, 20m required [Working Time Regulations 1998, reg. 12]
NEEDS_REVIEW e01 2026-11-02 weekly_rest: longest rest in the week of 2026-11-02 is 28h00m, 35h required [Working Time Regulations 1998, reg. 11]

Answer again with one JSON object of the same form, with an entry for every slot, and nothing else.
```

It first names what does not fit the brief, which can be a slot or an employee that does not exist, a slot given twice, two slots that overlap or a slot left empty. The findings follow, as `shiftproof check` prints them for the shifts that fit. Two slots that overlap are both left out of that check, since no rota can hold them, and what else is wrong with them only shows once the overlap is gone. A reply that could not be read gets the reason for that instead.

Everything in the message is about the model's own answer. It does not say who could work `s19`, how close the answer came or how the reference solves the week. Any of that would do a part of the work for the model, and the final rate would then measure the message. The code that writes it gets the brief and the answer and has no access to the key ([decision 206](DECISIONS.md)). Each kind of line stops after 20 with a count of the rest, because a week without a single break has a finding for almost every slot ([decision 207](DECISIONS.md)).

No answer in this suite is a refusal, so every one that fails is sent back, also a lawful one with an empty slot ([decision 205](DECISIONS.md)). Suite B lets a refusal stand because a reply to it would give away that somebody can cover. Here the task has said from the start that the week can be filled.

The loop measures whether a model can use a checker on a hard assignment. One answer places up to 40 shifts, and a shift that moves to somebody else can break a rule there. `greedy_checked` asks the checker about 200 times for one week, slot by slot, and passes 41.7 percent of them. A model hears from it twice at most, each time about a whole week. Whether it knows the law is a question for the first attempt, and only with `--rules unspecified`, because a finding names the limit that was missed.

The report gives the pass rate, the lawful rate and the coverage for the first and for the final attempt ([decision 208](DECISIONS.md)). The pass rate can stay the same while the answers change a lot. Say a model leaves 8 of 38 slots empty at first and breaks no rule, and then fills all of them and breaks one. Both attempts fail. The coverage rises from 79 to 100 percent and the lawful rate falls, so the two together show that it filled the week at the cost of a rule.

A brief is long. The longest of 540 has 40 slots and makes a text of 3,285 tokens, counted with the `o200k_base` encoding of tiktoken, and another model's own encoding can need more. Every attempt sends the text again with all the answers and messages so far, and the window of a local model has to hold all of it.

## Which set the answers belong to

Every set has the same case ids. `case-001` of seed 1 and `case-001` of seed 2 are different rotas, and a score alone would not show that the answers to one were compared with the key of the other. I tried it with a file that has every answer of seed 1 right. Against the key of seed 2 it gets 5 of 33 exact, which looks like a weak model.

So `cases`, `cover build` and `roster build` write a `manifest.json` next to the key. It has the suite, the seed, the number of copies and cases, the version of shiftproof and a fingerprint of the case files. The fingerprint is one sha256 over all files in `rotas/` or `cases/`, in the order of their names. Each file adds its name, a zero byte, its size in decimal digits, a zero byte and its content. With the size in front of the content, a byte that moves from the end of one file to the start of the next changes the fingerprint too. The key and the manifest are no part of it ([decisions 155 and 156](DECISIONS.md)).

A run works out the fingerprint of the files it reads and records it as `set` in the answers file, and `export` copies it from the log. `score` compares it with the manifest next to the key. If the two differ, it exits 2 with both fingerprints and no score. Answers without a `set` and keys without a manifest are older than the check or were written by hand. They are scored as before, with a note on stderr that the set was not verified ([decision 157](DECISIONS.md)).

A set that is edited after it was written no longer fits its manifest. The key was worked out from the files as they were, and one shift that starts an hour earlier can make its answer wrong. `run` notices this before it asks the model anything ([decision 158](DECISIONS.md)).

A match means that the answers were made on these case files. It does not mean that a model was run honestly, or run at all. The fingerprint can be typed into any file, and answers copied from the key would pass. In Suites A and B `score` also believes the manifest and does not read the case files again. In Suite C it has to read them, and it refuses files that no longer fit the manifest ([decision 200](DECISIONS.md)). The manifest holds the seed, from which anyone with this package can build the key, so a model must not see it.

## Comparing two runs

`shiftproof compare`, `cover compare` and `roster compare` take a key and two answers files, A and B, and say whether one did better. Both files have to name the set of the key. A difference between two sets would look just like a difference between two models, so there is no way to compare without knowing the set, and no option that forces it ([decision 159](DECISIONS.md)).

Each case has a pass rate in each file, which is the share of its runs that passed. A case passes as it does for `score`. In Suite A the answer has to be exact. In Suites B and C the final attempt counts, and with `--first-attempt` the first one, which leaves out what the model learned from the checker. If one run was limited, the cases it was never asked about are left out for both ([decision 160](DECISIONS.md)).

The report starts with the pass rate of each file and its interval, as `score` prints them. Those two intervals cannot settle the question. Each allows for the luck of getting easy or hard cases, but both files had the same cases and the same luck. The comparison therefore takes the difference between B and A in every case and asks how far the mean of these differences depends on which cases are in the set. It draws as many cases as there are, with repeats, and takes the mean of their differences. That is done 10,000 times, and the middle 95 percent of the results are the interval. This is a paired bootstrap, and its seed is fixed so that the same files always print the same text ([decision 161](DECISIONS.md)).

In the README, B passes three cases of 33 that A fails, and A passes two that B fails. The interval runs from -9.1 to +15.2 points, so the verdict is `no clear difference`. Three cases would not be enough even if A had none of its own. A draw of 33 cases misses all three about 4 percent of the time. That is more than the 2.5 percent cut off at the lower end, and the interval would start at 0. With a fourth such case it would be `B is better`.

The verdict comes from the interval alone. `B is better` means that all of it is above 0, `A is better` that all of it is below, and anything else is `no clear difference`. That last one does not say that the two runs are equally good. If the interval is also wider than 20 points, the report adds that the set is too small to tell. The counts of cases that only one side passed are there to be read and decide nothing ([decisions 162 and 163](DECISIONS.md)).

How small a drop can be noticed depends on the number of cases. I simulated a model A that passes 70 percent of the cases and a model B that passes fewer, each asked once. This is how often the verdict was `A is better`, as measured by [compare_power.py](../experiments/compare_power.py) with 2,000 comparisons for each number:

| B passes | 12 cases | 33 cases | 110 cases |
| --- | --- | --- | --- |
| 60% | 7% | 12% | 33% |
| 50% | 16% | 36% | 83% |
| 40% | 32% | 66% | 100% |
| 30% | 51% | 89% | 100% |

The two models failed independently of each other here. If they mostly fail on the same hard cases, a drop is easier to see, and the fall from 70 to 50 percent on 33 cases was noticed 62 percent of the time. When both passed equally often, one of them was still called better in 2 to 7 percent of the comparisons.

`--fail-if-worse` makes the command exit 1 if the verdict is `A is better`, so A has to be the saved run and B the new one. On 33 cases a real fall from 70 to 50 percent can easily pass this gate, so a set for a gate should have ten copies or more ([decision 164](DECISIONS.md)).

## Keeping results

A number in the README should come from a file that anyone can score again. Those files go into `results/`, and `shiftproof results table` makes the table in the README from them. A test compares the two, so a number that somebody typed there fails it. No model has been run for it yet, and the table is one line that says so.

A result is one answers file, as `run` writes it. It lies in a directory for its set, such as `results/a/seed-1-copies-10/`, next to the `manifest.json` of that set. The cases and the key are left out. The same seed gives the same set, so the manifest is enough to build both again ([decisions 176 and 177](DECISIONS.md)). `shiftproof results add` checks the fingerprint as `score` does and names the copy after the model, the rules, the limit on attempts, the settings and the prompt version. If that name is taken, the older file has to be removed by hand first.

`shiftproof results verify` builds every set in a temporary directory and compares its fingerprint with the manifest. Then it scores each answers file with the new key. It needs no network and no key for a provider.

A change to the generator moves the fingerprint, and the stored results are then stale. They answer rotas that this version no longer makes. `verify` fails until the same models have been run on the new set, and CI fails with it. I want that, because a table that kept the old rows would hold a new model against an old one on other cases ([decision 181](DECISIONS.md)). A change to a rule can do the same, because the rules help to choose the cases. If the rotas stay as they were and only the key moves, `verify` still passes. The scores can change then, and the test of the README asks for a new table.

A change to what a set contains must therefore come before the results that use it. The weak tells in Suite A were looked for and removed while `results/` was empty, so no run of a model was lost ([decision 227](DECISIONS.md)).

A file that passes `verify` is a set of answers to these exact cases, and the numbers in the table are what the scorer says about it. That is all it proves. The answers could be copied from the key, the name of the model is text that anyone can write, and nothing here signs a file.

The table shows the baselines and the probes on the same cases below the results. A pass rate of 60 percent in Suite B could pass for a good one without the row of `least_loaded`, which knows no rule and passes about two cases in three ([decision 183](DECISIONS.md)). The first column has the prompt version, the limit on attempts, the settings and, if a run was limited, how many of the cases it was asked about. Without them two runs of one model could look alike.

The seeds, the cases and the keys are public, since anyone can build them with this package. A model that was trained after a seed was published here could have seen the rotas and their answers, and its score would say less. The way around that is a set from a seed that nobody has published. `compare` only takes runs on one set, so the numbers of such a run cannot be compared with the stored ones. Every model in that comparison has to be run on the new seed.

Building the sets takes time. On my machine the table for ten copies takes about a second in Suites A and C and about four seconds in Suite B, and the test of the README pays that for each stored set.
