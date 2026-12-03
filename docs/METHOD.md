# Method

This page is about whether the numbers of shiftproof can be trusted. It says how a case gets its answer, how I tested whether the answers can be guessed without knowing a rule, and what a score leaves open. The claims link to the files, tests and decisions behind them. The [README](../README.md) shows how to run things, and [DESIGN.md](DESIGN.md) has the details.

## The question, and why code scores it

The question is whether a language model can apply the rules on working time to a rota. Suite A asks which rules a rota breaks, Suite B who can lawfully cover for a sick colleague, and Suite C who works each shift of a week.

These questions have answers that can be worked out. An adult who closes at 23:00 and opens at 07:00 has 8 hours of rest, and [the law of Great Britain](../src/shiftproof/jurisdictions/gb.yaml) asks for 11. I could have asked a second model whether the first one noticed. Its verdict would have been hard to reproduce or audit, so one [checker](../src/shiftproof/checker.py) in plain Python judges the rotas of all three suites. The same rota and configuration give the same findings every time, and each finding names its regulation ([DESIGN.md](DESIGN.md#the-model-proposes-and-code-decides)).

A score then rests on two things, my reading of the law and the cases. The reading is written down in [ASSUMPTIONS.md](../ASSUMPTIONS.md), with a source for every figure in [LEGAL_SOURCES.md](../LEGAL_SOURCES.md). The rest of this page is mostly about the cases.

## Where an answer comes from

A case of Suite A starts as a rota that keeps every rule. The [generator](../src/shiftproof/cases/generate.py) has the limits built in. It lets a shift start only when the rest after the last one is over, for example. Drawing rotas until one passes the checker would have been simpler, but then the checker would define what a clean rota is, and a clean rota could no longer test it ([decision 72](DECISIONS.md#generated-rotas)). [The tests](../tests/test_generate.py) measure the gaps, days off and hours again without calling a rule.

A [mutation](../src/shiftproof/cases/mutations.py) then changes one thing in the rota, such as a break that ends up a minute too short. Of every 11 cases, seven have a violation and one was left alone. The other three were changed and are still lawful. Most of them sit exactly on a limit, and some have a week of seven working days next to a long rest ([DESIGN.md](DESIGN.md#cases-with-a-known-answer)). No rota has two faults, because an agent that found one of them would be neither right nor wrong ([decision 82](DECISIONS.md#cases-with-a-known-answer)).

The mutation works out the finding it should cause from its own copy of the limits. The checker then runs on the changed rota, and what it finds goes into the key. If the two disagree about the rule that was aimed at, the build stops and shows both answers ([decisions 83, 84 and 89](DECISIONS.md#cases-with-a-known-answer), [test](../tests/test_cases.py)).

This catches slips in the code. It cannot catch a regulation that I misread, because the generator, the mutations and the rules all follow the same reading.

For Suite B a shift is taken out of a clean rota, and a [solver](../src/shiftproof/cover/solver.py) tries every colleague with every break from 0 to 60 minutes and records which of them the checker accepts ([decision 135](DECISIONS.md#covering-a-sick-call)). For Suite C all shifts are taken out and become open slots, so every week can be filled, and the checker judges the answer without comparing it with the original shifts ([decision 196](DECISIONS.md#filling-a-week)). Nothing in these two suites plays the part of the mutation, so a mistake in a rule would count as the truth there.

The answers are in `key.json`, apart from the case files. A run reads it only after the last reply has come in, and [tests](../tests/test_runner.py) check that nothing from it is in the samples or in what the run writes ([decision 118](DECISIONS.md#asking-a-model)).

All sets use the same case ids, so answers to one set could be scored against the key of another and would just look poor. Each set therefore has a `manifest.json` with a fingerprint of its case files. A run copies the fingerprint into its answers, and `score` refuses answers that name another set ([decisions 155 and 157](DECISIONS.md#sets-and-comparisons), [test](../tests/test_same_set.py)).

## Looking for tells

If changed rotas look different from clean ones, an agent can score well by noticing the difference and know nothing about rest or breaks. I call such a difference a tell.

The first Suite A was full of them. Its clean shifts came from nine templates on a grid of half hours ([decision 106](DECISIONS.md#generated-rotas)), with at least 13 hours between one shift and the next ([decision 74](DECISIONS.md#generated-rotas)). A shift that started at 08:59 could only be the work of a mutation. I had seen part of this coming. The lawful cases that sit exactly on a limit were there so that an odd time did not always mean a violation ([decision 85](DECISIONS.md#cases-with-a-known-answer)).

To see how bad it was I wrote probes. A probe is a method that looks at the surface of a rota, such as times, lengths and breaks, and compares no gap, age or limit ([probes.py](../src/shiftproof/scoring/probes.py)). I look at its verdicts, which only say whether a rota has a violation at all. The number to compare them with comes from `flag_all`, a baseline that calls every rota unlawful. It gets 21 of 33 verdicts right, because 21 of the 33 cases in a small set have a violation.

The first probe flagged every shift that the generator would not have made. It got 24 of the 33 right on seed 1, which looked like a small leak ([decision 102](DECISIONS.md#scoring)). The second, `odd_details`, looked for times off the half hour, unusual breaks and a few other oddities. It got all 33 right, and 98 percent over 150 seeds ([decision 103](DECISIONS.md#scoring)). A good verdict score on that set did not show that an agent knew a single rule.

The cause was that only mutations made irregular times, so I changed the generator to make them as well. Starts, lengths and breaks of clean shifts are now drawn by the minute ([decision 106](DECISIONS.md#generated-rotas)). About one draw in ten meets its limit exactly, since otherwise a gap of exactly 11 hours would have been the next tell ([decision 107](DECISIONS.md#generated-rotas)). How far a clear violation misses its limit is drawn too, because a fixed day of 8h45 gave itself away ([decision 110](DECISIONS.md#cases-with-a-known-answer)).

The price is that a clean rota no longer looks like one a manager would write. A shift from 08:37 to 12:45 is ordinary in it.

These are mean verdict rates over 50 seeds with 33 cases each, from [DESIGN.md](DESIGN.md#scoring). [probe_means.py](../experiments/probe_means.py) measures the right column, which also has the later changes described below. For the left one you need the code from before the first change, which is in the git history.

| Method | Before | Now |
| --- | --- | --- |
| `flag_all` | 63.6% | 63.6% |
| `off_template` | 73.0% | dropped |
| `odd_details` | 97.8% | 63.6% |
| `one_rule` | | 58.4% |
| `long_shifts` | | 51.5% |
| `many_shifts` | | 49.0% |
| `odd_breaks` | | 46.1% |
| `late_ends` | | 43.3% |
| `seven_days` | | 40.0% |

`off_template` is the first probe. It went away with the templates. `odd_details` finds something odd in every rota now, so it flags all of them and ties with `flag_all`. A probe that always says yes can no longer find a smaller tell, so I added narrower ones that look at a single feature each, or name a single rule ([decision 113](DECISIONS.md#scoring)).

[tests/test_probes.py](../tests/test_probes.py) keeps it that way. It builds the sets of 40 seeds and fails if the mean verdict of any probe is more than 5 points above `flag_all`. The standard error of such a mean is at most about 1.5 points ([decision 114](DECISIONS.md#scoring)). The first command runs the sweep. The other two are in the README as well and show the probes on a single set:

```sh
uv run pytest tests/test_probes.py
uv run shiftproof cases --seed 1 --copies 3 --out suite
uv run shiftproof baselines suite
```

That limit is weaker than it looks. A probe that flags 60 percent of the violations and 30 percent of the other cases has found a real tell, and it only ties with `flag_all`. A second limit therefore compares those two shares, which may be at most 10 points apart. The largest difference is 3 points, for `late_ends` ([decision 114](DECISIONS.md#scoring), [probe_shares.py](../experiments/probe_shares.py)). The 95 percent interval of such a difference reaches about 6 points to each side, so a tell of a few points can still pass this test.

I added the second limit because of `seven_days`. That probe flags anyone who works on all seven days of a week. It used to find every weekly rest violation without a false alarm, because no lawful rota here had such a week. The two shares were 14 points apart, and its mean verdict was still far below `flag_all`.

Counting to seven is a shortcut. Someone who works from Monday to Sunday and has the next Monday off can be within the law ([decision 115](DECISIONS.md#scoring)). One lawful case in seven now has a week like that, which is the share among the violations as well ([decision 223](DECISIONS.md#cases-with-a-known-answer)).

As a harder test I trained boosted decision stumps on 95 surface features of 9,900 cases. On 9,900 other cases they got 63.6 percent of the verdicts right, the same as `flag_all` ([decision 116](DECISIONS.md#scoring), [stumps.py](../experiments/stumps.py)).

That match is weak evidence. Of the 21 violations in 33 cases, six are a gap that is too short and three are a week of seven shifts. A program that finds those nine and nothing else gets no more verdicts right than `flag_all`, because the 24 cases that remain are half violations and half lawful ([decision 220](DECISIONS.md#scoring)).

So the script also measures how often the stumps rank a violation above a lawful case, which would be 50 percent if they had found nothing. With the 95 features it was 57 to 59 percent. To see what they had found, I ranked the cases by one feature at a time ([single_features.py](../experiments/single_features.py)). A tie counts as half there. A violation had the higher number of shifts 53.5 percent of the time, because filling two days off adds two shifts. For breaks of 19 minutes it was 54.2 percent, because the mutation had cut a break to that length.

The lawful weeks of seven days took care of the shifts. To make a break too short, the mutation now swaps it with a shorter one from another shift, so the rota has the same breaks as before ([decision 224](DECISIONS.md#cases-with-a-known-answer)). Lawful cases start from rotas that a violation would have fitted as well ([decision 225](DECISIONS.md#cases-with-a-known-answer)). Now the number of shifts ranks a violation higher 50.6 percent of the time, the breaks of 19 minutes 49.7 percent, and the stumps 50 to 51. With this many cases, chance alone gives 48.8 to 51.2.

I then gave the stumps the gaps between shifts, the shifts per week and day, and the ages as well. With these 128 features the ranking is 62.5 percent. It was 70 before the changes, when they used the shortest gap and the most shifts in one week. Now they use only the shortest gap, which is what the rule on daily rest looks at. Even so, they get no more than 63.6 percent of the verdicts right.

The stumps had no feature that joins two numbers of one shift. A program that is given those can learn a rule from examples, such as a short break in a long shift. Probes and stumps can find a tell, and they cannot prove that none is left. I know of three small traces that they did not find ([decision 226](DECISIONS.md#cases-with-a-known-answer)).

Suites B and C have probes and tests of the same kind. In Suite B a probe that refuses long vacancies passes 52.1 percent of the cases over 40 seeds, and the best baseline 66.2 ([DESIGN.md](DESIGN.md#covering-a-sick-call), [test](../tests/test_cover_baselines.py)). That baseline picks whoever has the fewest hours that week and knows no rule, so a model has to do clearly better than two cases in three. In Suite C a probe that lets the employees take turns passes 2.5 percent, and one that goes by the weekday passes none ([decision 199](DECISIONS.md#filling-a-week), [test](../tests/test_roster_methods.py)).

## What the scores mean

An answer in Suite A passes if it names the rule, the employee and the date of every violation and claims nothing else. The report also shows two looser levels, one for the verdict and one for the right rule and employee, so an answer that is only wrong about the date can be told from one that is wrong about everything ([decision 93](DECISIONS.md#scoring)).

A reply has to be one JSON object, alone or in one fenced block. With a sentence in front of it the case counts as `no answer`, because rescuing some replies would mean helping some models more than others ([decision 119](DECISIONS.md#asking-a-model)). A reply that cannot be read costs that one case. The rest of the run is scored as usual ([decision 94](DECISIONS.md#scoring), [test](../tests/test_scoring.py)).

The false positive rate has a line of its own, since I count a false violation as worse than a missed one. `flag_all` shows why it is needed. It gets 64 percent of the verdicts right and is wrong about every lawful rota ([DESIGN.md](DESIGN.md#scoring)).

Every pass rate has a 95 percent Wilson interval over the cases. Asking about the same cases again does not narrow it, because that says nothing about other rotas. I simulated an agent with a true rate of 70 percent that gives the same answers to 33 cases in five runs. An interval over all 165 attempts held the true rate 66 percent of the time, and one over the 33 cases 97 percent, as measured by [interval_coverage.py](../experiments/interval_coverage.py) ([decision 98](DECISIONS.md#scoring), [test](../tests/test_scoring.py)).

Several runs do give pass^k, the chance that an agent gets one case right k times in a row. An agent that passes a case in two runs of three has a pass^1 of 67 percent, a pass^2 of 33 and a pass^3 of 0 ([stats.py](../src/shiftproof/scoring/stats.py), [test](../tests/test_stats.py)). It has no interval, because I know none that I would trust with so few cases ([decision 99](DECISIONS.md#scoring)).

Suites B and C send a failed answer back with what was wrong, so they report the first and the final attempt apart. The final rate also rewards guessing. Naming a colleague at random, always with an hour's break, would pass 27 percent of the cases of Suite B with one answer and 55 percent with three different names ([DESIGN.md](DESIGN.md#asking-a-model-for-cover), [random_cover.py](../experiments/random_cover.py)).

`compare` takes two runs on the same set and looks at the difference in each case. It draws cases with repeats 10,000 times, and the middle 95 percent of the mean differences are the interval. The seed is fixed, so the same two files always give the same text ([decision 161](DECISIONS.md#sets-and-comparisons), [test](../tests/test_paired.py)). If the interval holds 0, the verdict is `no clear difference`. With 12 to 33 cases that mostly means that there are too few of them ([decision 163](DECISIONS.md#sets-and-comparisons)).

I also simulated a model that passes 70 percent of the cases against one that passes 50. `compare` noticed the difference 16 percent of the time with 12 cases, 36 percent with 33 and 83 percent with 110 ([DESIGN.md](DESIGN.md#comparing-two-runs), [compare_power.py](../experiments/compare_power.py)). The method can also be too sure of itself. Four cases that only one side passed are enough for a verdict, and a two-sided sign test at the same level would ask for six ([decision 161](DECISIONS.md#sets-and-comparisons)).

## Where a language model can appear

Only the package [`shiftproof.runner`](../src/shiftproof/runner) may import Inspect AI, the library that calls the model, and [a test](../tests/test_architecture.py) fails if another module does. The library is an optional extra. [CI](../.github/workflows/ci.yml) runs the checks and the tests once without it, which shows that building, checking and scoring cases do not need it ([decision 129](DECISIONS.md#tooling-and-layout)).

The model gets a text and returns a reply. Code writes the text from the configuration that the checker reads ([decision 120](DECISIONS.md#asking-a-model)), and the function behind `score` judges the reply ([decision 117](DECISIONS.md#asking-a-model)). The message about a failed answer in Suites B and C is written by code as well ([decision 145](DECISIONS.md#asking-a-model-for-cover)).

Nothing in scoring asks a model. Inspect AI has a scoring step that could, and [the runner](../src/shiftproof/runner/run.py) calls it with the model set to `none`.

## What this does not show

- The law is my reading of it, and a VIOLATION can describe a lawful rota, because both countries relax the rules in cases that a rota does not show ([A10 and A24](../ASSUMPTIONS.md)).
- The minimum working age of Great Britain is still UNVERIFIED, as is the Irish one before July 2002 ([LEGAL_SOURCES.md](../LEGAL_SOURCES.md)). A finding that relies on it asks for a review and never claims a violation.
- Only the checker covers Ireland. The generated rotas, the prompts and all three suites are Great Britain only ([README](../README.md#limits)).
- The cases are synthetic and small. A rota of Suite A has [six employees and two weeks](../src/shiftproof/cases/build.py), and a week of Suite C has at most [40 slots](../src/shiftproof/roster/build.py). No generated rota has a night shift or a split shift ([decision 75](DECISIONS.md#generated-rotas)).
- Nothing here says how a model would do on the rota of a real workplace.
- A rota of Suite A has one fault or none, and no right answer is a NEEDS_REVIEW. The score does not show whether a model finds a second fault or knows when to leave a decision to a person ([DESIGN.md](DESIGN.md#cases-with-a-known-answer)).
- No rule adds up an adult's week. An answer that passes in Suite B or C, and a lawful case of Suite A, can have somebody working more than 48 hours ([decision 111](DECISIONS.md#generated-rotas)).
- The key takes a side on a point that regulation 11 leaves open. It counts a rest over Sunday midnight for both weeks, although a literal reading cuts that rest in two ([A17](../ASSUMPTIONS.md)). Of 3,300 cases of Suite A, 131 are lawful only under the reading of the key, and a model that cuts weeks at midnight is marked wrong there (decisions [88](DECISIONS.md#cases-with-a-known-answer), [115](DECISIONS.md#scoring) and [223](DECISIONS.md#cases-with-a-known-answer)). The text of `--rules given` states this reading, and the one of `unspecified` does not.
- Each suite has one prompt for each of the two modes. Nothing here measures how much a score depends on its wording.
- Seeds, cases and keys are public, so a model may have been trained on them. A set from an unpublished seed avoids that, and runs on it cannot be compared with the stored ones ([DESIGN.md](DESIGN.md#keeping-results)).
- A file that passes `shiftproof results verify` is a set of answers to these exact cases. It does not prove that a model gave them ([DESIGN.md](DESIGN.md#keeping-results)).
- The stumps and the ranking by one feature ran on Suite A only. For the other two suites there are three probes, one in Suite B and two in Suite C, and no program was trained to look for tells in them.
- Three small traces are left in the cases of Suite A ([decision 226](DECISIONS.md#cases-with-a-known-answer)). [The stumps](#looking-for-tells) did not find them, and a program that learns better or sees more cases may.
- The numbers of the stumps, the simulations, the random names and the probes of Suite A come from the scripts in [experiments/](../experiments/README.md), and each is one measurement with one seed. The pass rates of the probes in Suites B and C have no script there ([decision 221](DECISIONS.md#tooling-and-layout)).
- No result of a real model is in the repository yet ([results/](../results)).
