# shiftproof

An eval harness for language models that work on shift rotas. It gives a model one of three tasks and scores the answer with plain Python, under the working time law of Great Britain. No model judges another.

| Suite | What the model is asked | Commands |
| --- | --- | --- |
| [A](#suite-a-cases-with-a-known-answer) | Which rules does this rota break? | `cases`, `run`, `score` |
| [B](#suite-b-covering-a-sick-call) | Who can lawfully cover for a sick colleague? | `cover` |
| [C](#suite-c-filling-a-week) | Who works each open slot of this week? | `roster` |

This is a toy harness and not legal advice, and it must not be used to decide whether a real rota is lawful. No results of a real model are in the repository yet.

Someone closes at 23:00 and opens at 07:00 the next day. That leaves 8 hours of rest, and daily rest for an adult has to be 11. Whether a model was right about such a night should not depend on the opinion of a second model, which would be hard to reproduce or audit. Here the same rules judge every rota in the same way, and each finding names the regulation it comes from.

You need [uv](https://docs.astral.sh/uv/) and no API key to check that rota:

```sh
git clone https://github.com/hasanansari/shiftproof.git
cd shiftproof
uv sync
uv run shiftproof check examples/rotas/close_then_open.json
```

The command exits 1, because it finds a violation, and prints:

```text
VIOLATION e1 2026-11-02 daily_rest: longest rest in the 24 hours from a shift start is 8h00m, 11h required [Working Time Regulations 1998, reg. 10]
1 violation, 0 need review
```

There are four rules, daily rest, breaks, weekly rest and a cap on a young worker's hours. The checker knows them for Great Britain and for [Ireland](#great-britain-and-ireland). No model writes a rota from nothing. The nearest thing is Suite C, where it fills the fixed slots of a week. [Limits](#limits) says what else is left out.

[docs/METHOD.md](docs/METHOD.md) says where the answers to the cases come from, how I looked for shortcuts that would give them away, and what a score leaves open.

## Checking a rota

Fourteen small rotas to try are in [examples/rotas](examples/rotas). A rota can declare the dates it covers and that an employee gets weekly rest over a fortnight, and `seven_days_straight.json` and `fortnight_off.json` show how. `check` exits 1 if it finds a violation and 2 if it cannot judge the file.

`config` prints the parameters of a jurisdiction for a date, with the source and status of each:

```sh
uv run shiftproof config GB --as-of 2026-06-01
```

Once the dependencies are installed, the tests and every command except `run`, `cover run` and `roster run` need no network and no API key. With `--dry-run` those three do without them as well ([What a run costs](#what-a-run-costs)).

## Suite A: cases with a known answer

An eval needs rotas whose answer is known. `cases` changes [generated rotas](#generating-a-rota) in eleven known ways, such as a break one minute too short, and leaves some as they are. Each rota gets its own file in `rotas/`, and `key.json` holds the findings each should have. `manifest.json` has the seed and a fingerprint of the rotas. An agent must only see `rotas/`.

```sh
uv run shiftproof cases --seed 1 --copies 3 --out suite
```

```text
33 cases: 21 with a violation, 12 clean
```

### Scoring answers

An agent's task is to say what is wrong with each rota. `shiftproof score` compares its answers with `key.json`, and a case passes when the rule, employee and date of every finding match. `baselines` puts ten methods without a model through the same scorer. Those with a star are probes, which look for traces of how the cases were built. The brackets hold 95 percent intervals.

```sh
uv run shiftproof baselines suite
```

```text
method        verdict          false positives  located          exact
null          36% (22-53)      0% (0-24)        36% (22-53)      36% (22-53)
flag_all      64% (47-78)      100% (76-100)    0% (0-10)        0% (0-10)
random        39% (25-56)      63% (36-84)      14% (6-29)       14% (6-29)
odd_details*  64% (47-78)      100% (76-100)    0% (0-10)        0% (0-10)
long_shifts*  61% (44-75)      50% (25-75)      18% (9-34)       18% (9-34)
odd_breaks*   48% (33-65)      42% (19-68)      21% (11-38)      21% (11-38)
late_ends*    48% (33-65)      17% (5-45)       30% (17-47)      30% (17-47)
many_shifts*  45% (30-62)      42% (19-68)      21% (11-38)      21% (11-38)
one_rule*     67% (50-80)      75% (47-91)      12% (5-27)       12% (5-27)
seven_days*   39% (25-56)      17% (5-45)       39% (25-56)      39% (25-56)
```

`flag_all` flags every rota. Only `one_rule` gets more verdicts right here, by a single case, and over 50 sets it is five points behind. `seven_days` finds the three violations of weekly rest and also flags two lawful rotas, in which somebody works seven days with two free ones right before or after.

Every set has the same case ids, so `score` compares the fingerprint in an answers file with the one in `manifest.json`. If the answers were made on another set it exits 2 without a score.

### Running a model

`run` asks a model about every rota in a set and scores its answers. It calls the model through [Inspect AI](https://inspect.aisi.org.uk), which is an optional extra. The only provider tried so far is Ollama on my own machine, with a few cases of each suite to check that it works.

```sh
uv sync --extra eval
uv run shiftproof run suite --model mockllm/model --limit 3 --out mock-run
```

`mockllm/model` is Inspect's mock. It gives the same sentence to every question, so all of its answers are unreadable. The report of this mock run starts with:

```text
model: mockllm/model
prompt v1, rules given, 1 epoch of 3 cases
not asked and not scored: 30 cases of the key
3 cases, 1 run, with 95% intervals
verdict: 0% (0-56), 0 of 3
located: 0% (0-56), 0 of 3
exact: 0% (0-56), 0 of 3
```

The mock needs the network once, to download the vocabulary that it counts tokens with.

Add `--dry-run` to see the size of a run first, as in [What a run costs](#what-a-run-costs).

For a real model, `--model` takes the name that [Inspect's provider page](https://inspect.aisi.org.uk/providers.html) gives, hosted or local. Most providers also need a package of their own, which that page names, and `uv run --with openai shiftproof run ...` adds one for a single run. API keys are read from the environment and never written to a file. `--rules unspecified` names the four rules without their numbers, so that the model has to know them.

A local Ollama server needs a window that fits the text. Mine starts with 4,096 tokens and cut a prompt of 5,911 down to 2,050 without an error, so I start it with `OLLAMA_CONTEXT_LENGTH=16384 ollama serve`.

A model that reasons can go on for a very long time, and Ollama does not stop it. `--max-tokens 50000` ends each answer after 50,000 tokens, also in `cover run` and `roster run`. An answer that is cut before its JSON is complete counts as `no answer`.

`--reasoning-effort low`, `--temperature` and `--sampling-seed` also go to the model. The report, the name of a stored result and its row in the table say which of these four were set. A provider can ignore a setting, and nothing in the files would show it.

Inspect starts with up to 20 requests at once. If your server answers one at a time, add `--max-connections 1`, so that the time of a case in the log does not include waiting for others.

`mock-run` then holds Inspect's log and an `answers.json` that `shiftproof score` reads. With `--price-in` and `--price-out`, `score` adds what a passing case cost at your prices.

## Suite B: covering a sick call

Suite B asks for a decision. An employee calls in sick, and a colleague has to take exactly that shift. The agent names the colleague and the unpaid break, as in `{"cover": {"employee_id": "e03", "unpaid_break_minutes": 30}}`, or answers `{"cover": null}` if nobody can take it lawfully.

```sh
uv run shiftproof cover build --seed 1 --copies 3 --out sick-calls
uv run shiftproof cover baselines sick-calls
```

`build` writes the cases to `cases/` and the answers to `key.json`. A case is `none`, `one`, `few` or `many` after the number of colleagues who can lawfully cover, and `few` means two or three. `baselines` prints:

```text
12 cases, 3 none, 3 one, 3 few, 3 many, with 95% intervals

method          passed           unlawful cover   wrong refusal
refuse_all      25% (9-53)       0% (0-24)        100% (70-100)
random_cover    23% (8-52)       22% (7-50)       0% (0-30)
first_free      42% (19-68)      58% (32-81)      0% (0-30)
least_loaded    67% (39-86)      33% (14-61)      0% (0-30)
short_vacancy*  42% (19-68)      50% (25-75)      11% (2-43)
solver+         100% (76-100)    0% (0-24)        0% (0-30)

* a probe that looks for traces of how the cases were built
+ the solver that made the key, which has to pass every case
```

An unlawful cover is one that leaves a finding. `random_cover` fails mostly in another way, because it picks colleagues who are already at work. `least_loaded` gives the shift to whoever has the fewest hours that week and never looks at the law. `shiftproof cover score` compares a file of answers with the key, and like `score` it refuses answers that were made on another set.

### Running Suite B

`cover run` asks a model about the sick calls. An answer that fails the checks goes back with what they found, and the model may answer again. A refusal ends the case, right or wrong. There are three attempts for each case unless `--attempts` says otherwise.

```sh
uv run shiftproof cover run sick-calls --model mockllm/model --limit 3 --out mock-cover
```

The mock never gives a readable answer, so it uses up its attempts. The report of this mock run of Suite B starts with:

```text
model: mockllm/model
prompt v1, rules given, 1 epoch of 3 cases
up to 3 attempts for each case
not asked and not scored: 9 cases of the key
3 cases, 1 run, with 95% intervals
passed on the first attempt: 0% (0-56), 0 of 3
passed on the final attempt: 0% (0-56), 0 of 3
repaired: 0 of the 3 that failed at first
mean number of attempts: 3.0
```

`cover run` has a `--dry-run` too ([What a run costs](#what-a-run-costs)).

The first attempt shows what a model makes of the rules, and the final one also whether it can use a checker. For a real run, build the set with `--copies 10` or more, because half of 12 cases passed gives an interval from 25 to 75 percent, and half of 40 gives 35 to 65.

## Suite C: filling a week

Suite C hands over a whole week. The agent gets four to eight employees and a list of slots with a start and an end, and says who works each slot and with what unpaid break, as in `{"assignments": [{"slot": "s01", "employee_id": "e03", "unpaid_break_minutes": 30}]}`.

```sh
uv run shiftproof roster build --seed 1 --copies 3 --out open-weeks
uv run shiftproof roster baselines open-weeks
```

`build` sorts the weeks into three bands by the number of slots for each employee, and prints:

```text
9 cases: 3 loose, 3 normal, 3 tight
```

`baselines` prints:

```text
9 cases, 3 loose, 3 normal, 3 tight, with 95% intervals

method          passed           lawful           coverage  loose     normal    tight
empty           0% (0-30)        100% (70-100)    0.0%      0%        0%        0%
random_assign   0% (0-30)        0% (0-30)        59.3%     0%        0%        0%
first_free      0% (0-30)        0% (0-30)        100.0%    0%        0%        0%
greedy_checked  33% (12-65)      100% (70-100)    96.5%     100%      0%        0%
round_robin*    0% (0-30)        0% (0-30)        100.0%    0%        0%        0%
by_weekday*     0% (0-30)        0% (0-30)        5.4%      0%        0%        0%
reference+      100% (70-100)    100% (70-100)    100.0%    100%      100%      100%

loose, normal, tight: the share of the cases in that band that passed
* a probe that looks for traces of how the cases were built
+ the shifts that the slots were made from, which have to pass every case
```

A case passes if every slot is filled once, nobody is in two places and the checker finds nothing. Coverage is the share of slots with an assignment that can be used. `first_free` fills every slot and breaks a rule in every week. `greedy_checked` gives each slot to the first employee who stays within the rules, and by the weekend it often has nobody left.

The slots are fixed, so this is not free scheduling. An agent cannot move or split a slot, and it is told nothing about availability, preferences or demand. Each week comes from a generated rota that keeps the rules, so all of its slots can be filled. `shiftproof roster score` judges a file of answers with the checker. It needs the `cases` directory next to the key, because the key has no times in it.

### Running Suite C

`roster run` asks a model to fill the weeks. An answer that fails goes back with a list of the empty, repeated and overlapping slots and with what the checker found, and the model may answer again. As in Suite B there are three attempts unless `--attempts` says otherwise.

```sh
uv run shiftproof roster run open-weeks --model mockllm/model --limit 3 --out mock-week
```

The mock cannot answer this either. The report of this mock run of Suite C starts with:

```text
model: mockllm/model
prompt v1, rules given, 1 epoch of 3 cases
up to 3 attempts for each case
not asked and not scored: 6 cases of the key
3 cases, 1 run, with 95% intervals
passed on the first attempt: 0% (0-56), 0 of 3
passed on the final attempt: 0% (0-56), 0 of 3
repaired: 0 of the 3 that failed at first
mean number of attempts: 3.0
```

The dry run in [What a run costs](#what-a-run-costs) is one of this suite.

The lawful rate and the coverage follow, also for both attempts. For a real run, build the set with `--copies 10` or more, because one week in three passed gives an interval from 12 to 65 percent on these 9 weeks and from 19 to 51 on 30.

## What a run costs

With `--dry-run`, the commands `run`, `cover run` and `roster run` build the same prompts, print how many tokens the run would take and ask nobody. The model name and the prices here are made up.

```sh
uv run shiftproof roster build --seed 1 --copies 10 --out thirty-weeks
uv run shiftproof roster run thirty-weeks --model openai/example --dry-run --price-in 1 --price-out 4
```

The second command prints:

```text
dry run of Suite C, no model was asked
model: openai/example
prompt v1, rules given, 1 epoch of 30 cases
up to 3 attempts for each case
calls for first attempts: 30, 30 cases x 1 epoch

prompt of a first attempt        characters       tokens
shortest                              4,670        2,335
median                                5,957        2,979
longest                               7,430        3,715
all calls                           180,033       90,024

tokens: an estimate, characters / 2, that can be off by a quarter in either direction and is not the count of any provider

the whole run                         calls    tokens in   tokens out         cost
every case passes at once                30       90,024       18,000       0.1620
every case uses every attempt            90      351,072       54,000       0.5671

each later attempt sends the whole conversation again
a guess: 600 tokens in an answer (--assume-answer-tokens)
a guess: 300 tokens in the feedback to an answer (--assume-feedback-tokens)
not included: a model that reasons before it answers can use many times more tokens out
cost at your prices: 1 in and 4 out per million tokens
```

The figures are an estimate from the length of the prompts and two guesses, they leave out what a model spends on reasoning, and the prices are the ones you give. In a run with `--max-tokens`, the same number for `--assume-answer-tokens` shows how many tokens out there can be at most.

## Comparing two runs

`compare` goes through two answers files case by case and says whether one run did better. No model wrote the two files below. I filled them in with `null` and `seven_days`, two of the methods in the table of Suite A, so that you can try the command on `suite`.

```sh
uv run shiftproof compare suite/key.json examples/answers/null.json examples/answers/seven_days.json
```

```text
A
  model: baseline/null
  prompt none, rules unspecified, 1 epoch of 33 cases
B
  model: baseline/seven_days
  prompt none, rules unspecified, 1 epoch of 33 cases

33 cases compared on exact answers, with 95% intervals
A passed: 36% (22-53), 12 of 33
B passed: 39% (25-56), 13 of 33
B minus A: +3.0 points (-9.1 to +15.2)
cases passed by A only 2, by B only 3, by both 10, by neither 18
  (a case counts as passed here if at least half of its runs passed)

no clear difference
the set is too small to tell, use more copies
```

B passed three cases that A did not, and lost two. That could be the luck of which rotas are in the set, so the verdict stays open. It does not say that the two are equally good.

With `--fail-if-worse` the command exits 1 when A is better. A pipeline can use that to hold a changed prompt or model against a saved run:

```sh
uv run shiftproof compare SET_DIR/key.json OLD_RUN/answers.json NEW_RUN/answers.json --fail-if-worse
```

The names in capitals stand for directories of your own.

A gate on 33 cases catches only large drops. In a simulation it noticed a fall from 70 to 50 percent about one time in three, and with 110 cases about four times in five ([docs/DESIGN.md](docs/DESIGN.md)).

`cover compare` and `roster compare` do the same for Suites B and C. They look at the final attempts, or at the first ones with `--first-attempt`. All three commands refuse files that were made on different sets or do not name their set.

## Results

The table is what `uv run shiftproof results table` prints for the answers files in [results/](results), and a test fails if the two differ. `uv run shiftproof results verify` builds the sets again and proves that each file is a set of answers to these exact cases, though it cannot tell whether a model was really run.

<!-- results:start -->
No results have been added yet.
<!-- results:end -->

A run is added like this, with your own values for the names in capitals. For Suite B the first two commands are `cover build` and `cover run`, and for Suite C `roster build` and `roster run`.

```sh
uv run shiftproof cases --seed SEED --copies COPIES --out SET_DIR
uv run shiftproof run SET_DIR --model PROVIDER/MODEL --out RUN_DIR
uv run shiftproof results add SET_DIR RUN_DIR/answers.json
uv run shiftproof results table --write-readme
uv run shiftproof results verify
```

## Great Britain and Ireland

The four rules have figures for Great Britain and for Ireland, and each employee in a rota names one of them. In `side_by_side.json` two colleagues work the same two shifts, one in Dublin and one in London:

```sh
uv run shiftproof check examples/rotas/side_by_side.json
```

```text
VIOLATION dublin 2026-11-02 breaks: 5h30m of working time, longest break 0m, 15m required [Organisation of Working Time Act 1997, s. 12]
VIOLATION dublin 2026-11-03 breaks: 6h40m of working time, longest break 20m, 30m required [Organisation of Working Time Act 1997, s. 12]
2 violations, 0 need review
```

Great Britain asks for a break of 20 minutes after 6 hours of work. Ireland asks for 15 minutes after 4 hours 30 minutes, and for 30 after 6 hours. The London colleague had enough on both days.

The figures of each country are in a file of their own, and no rule names a country. The plan was that Ireland would need only its file. It also took five new kinds of parameter, which [docs/DESIGN.md](docs/DESIGN.md) goes through.

## Generating a rota

Every case of the three suites starts as a generated rota. `generate` writes one that passes every rule, and the same options always give the same file.

```sh
uv run shiftproof generate --seed 7 --employees 4 --weeks 1 --young 1 --out rota.json
uv run shiftproof check rota.json
```

The check prints:

```text
no findings
```

The generator and the rules share one reading of the law, so a mistake in it would not show here. [docs/DESIGN.md](docs/DESIGN.md) says what else the generator leaves out.

## Limits

Only the checker covers Ireland. Everything else is Great Britain only, which means the generated rotas, all three suites, the baselines and the prompts for models. Northern Ireland has regulations of its own and no file here, so a rota that names it is refused. US law is out of scope. Both countries limit night work for young workers, and no rule checks that.

A VIOLATION can describe a lawful rota. Both countries relax every rule in cases that a rota does not show (A10 and A24 in [ASSUMPTIONS.md](ASSUMPTIONS.md)), a paid break looks like no break (A14), and a night shift counts wholly toward the day it starts (A12). A clean result can hide a short night, because one long rest anywhere in the 24 hours from a shift start is enough (A7). No rule adds up an adult's week, so a week filled in Suite C can pass with more than 48 hours for somebody, and some lawful cases of Suite A have such a week.

Suite C assigns a fixed list of slots for one week. It has no availability, no preferences and no forecast of demand. The model is told that every week can be filled, so the suite does not show whether it would notice one that cannot.

A NEEDS_REVIEW leaves the decision to a person. In Great Britain the finding can rely on the minimum working age, which is still UNVERIFIED there. Other findings depend on something that the law or the rota leaves open, such as the days around the rota (A20) or the day on which an Irish week begins (A29).

## Development

The package supports Python 3.11 and later. I develop on 3.15, which uv downloads if it is missing. CI runs the tests and these checks:

```sh
uv run pytest
uv run ruff check
uv run ruff format --check
uv run mypy
```

It runs everything without the `eval` extra, and mypy and the tests again with it. Another job installs the built package on its own and builds a set of each suite with it.

The scripts in [experiments/](experiments/README.md) measure the numbers that [docs/METHOD.md](docs/METHOD.md) gives for the probes, the stumps and the simulations.

`uv run pre-commit install` sets up a hook that lints, formats and type checks on each commit.

License: MIT, see [LICENSE](LICENSE).

The design is in [docs/DESIGN.md](docs/DESIGN.md), the individual choices are in [docs/DECISIONS.md](docs/DECISIONS.md), the reading of the law is in [ASSUMPTIONS.md](ASSUMPTIONS.md), and [LEGAL_SOURCES.md](LEGAL_SOURCES.md) gives the source of every parameter and says which are UNVERIFIED.
