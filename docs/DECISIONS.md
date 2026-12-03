# Decisions

The decisions are grouped by subject. Their numbers follow the order in which they were made, so they jump around under each heading, and this index finds one by its number. A superseded decision keeps its number and names the one that replaced it.

<!-- index:start -->
1. I develop on Python 3.15 and support 3.11 onwards ([Tooling and layout](#tooling-and-layout))
2. CI tests 3.11, 3.12 and 3.15 ([Tooling and layout](#tooling-and-layout))
3. Domain models are immutable and reject unknown fields ([Rules](#rules))
4. Shift and finding times are stored with a fixed UTC offset ([Time and ages](#time-and-ages))
5. A shift may start the instant another ends, so back-to-back shifts do not overlap ([Time and ages](#time-and-ages))
6. Time zone names must appear in the IANA list ([Time and ages](#time-and-ages))
7. `tzdata` is not a dependency, to keep the runtime dependencies minimal ([Time and ages](#time-and-ages))
8. An unpaid break must be shorter than its shift ([Time and ages](#time-and-ages))
9. `Severity`, `Finding`, `Rule` and the registry live in `model.py`, because they are domain types and the module is still small. Superseded by 16 ([Tooling and layout](#tooling-and-layout))
10. Findings sort by business date, employee, rule and span, then by serialised form, so ties can never depend on which rule ran first ([Rules](#rules))
11. Jurisdiction configuration is a read-only mapping for now, and its schema will be designed with the first rules. Superseded by 26 ([Configuration](#configuration))
12. The registry holds one instance of each rule class ([Rules](#rules))
13. Ruff caps McCabe complexity at 4, which keeps functions small enough to review ([Tooling and layout](#tooling-and-layout))
14. Pre-commit hooks call the locked tools through `uv run`, so hooks and CI use the same versions ([Tooling and layout](#tooling-and-layout))
15. Ruff also runs PLR, RET and PERF, with arguments capped at 5, branches at 5, returns at 3 and statements at 15, so that tooling enforces the size limits ([Tooling and layout](#tooling-and-layout))
16. The rule protocol and registry moved to `rules/registry.py`, which replaces 9 ([Tooling and layout](#tooling-and-layout))
17. Age bands are dated, sourced entries like the rule parameters, since they are legal figures too ([Time and ages](#time-and-ages))
18. Breaks are a list of thresholds ([Configuration](#configuration))
19. Weekly rest is a list of alternatives, each a number of rest periods within a window ([Configuration](#configuration))
20. Young worker hour caps have no adult values ([Configuration](#configuration))
21. A jurisdiction file names itself with any two-letter code ([Configuration](#configuration))
22. `minimum_working_age` is 16 and UNVERIFIED ([Time and ages](#time-and-ages))
23. Young worker hours are UNVERIFIED. Superseded by 66 ([Configuration](#configuration))
24. Weekly rest cites a copy of the Regulations as made, because GOV.UK omits one adult option ([Configuration](#configuration))
25. A 29 February birthday falls on 1 March in other years ([Time and ages](#time-and-ages))
26. Rules receive a `ResolvedConfig` in place of the mapping in 11, so parameters arrive typed, dated and sourced ([Configuration](#configuration))
27. `config` prints the resolved model as YAML ([Configuration](#configuration))
28. `config` requires `--as-of`, so its output never depends on the day the command runs ([Configuration](#configuration))
29. The model runner will be `shiftproof.runner`, the only package that may import `inspect_ai` ([Tooling and layout](#tooling-and-layout))
30. Daily rest looks at the 24 hours from every shift start and merges failing windows that overlap ([Rules](#rules))
31. Daily rest windows that only touch stay separate, because a window excludes its end ([Rules](#rules))
32. A CHILD is skipped shift by shift ([Rules](#rules))
33. A merged finding takes its date, required hours and severity from its first window ([Rules](#rules))
34. A daily rest finding for a young worker is NEEDS_REVIEW while the age bands are UNVERIFIED, because a wrong band could undo it. Superseded by 38 ([Rules](#rules))
35. `rules/__init__.py` imports every rule module ([Rules](#rules))
36. The helpers that build a finding take a `SourcedEntry` protocol and an `Occurrence` value ([Rules](#rules))
37. The upper age limit for young workers and the minimum working age used to be a single entry, which was UNVERIFIED as a whole ([Time and ages](#time-and-ages))
38. A daily rest finding for a 17-year-old is a VIOLATION, and one for a 16-year-old is NEEDS_REVIEW ([Rules](#rules))
39. Breaks are judged per employee and business date ([Rules](#rules))
40. When a day exceeds several break thresholds, the longest break among them is required ([Rules](#rules))
41. Only the longest single break is compared with the requirement ([Rules](#rules))
42. Time off between two shifts on the same business date counts as a break ([Rules](#rules))
43. A young worker whose breaks are long enough only when added together gets NEEDS_REVIEW, although every entry behind the finding is IN_FORCE ([Rules](#rules))
44. What two rules share lives outside the rule modules ([Tooling and layout](#tooling-and-layout))
45. `tests/` is a package, so test files import shared builders from `tests.builders` without path settings ([Tooling and layout](#tooling-and-layout))
46. `check` uses the parameters in force on the first business date in the rota, and `--as-of` replaces that date ([Configuration](#configuration))
47. One date covers the whole rota ([Configuration](#configuration))
48. An employee whose jurisdiction has no configuration file stops the whole check, and the error names the jurisdiction ([Configuration](#configuration))
49. `check` exits 0 without a VIOLATION, 1 with at least one, and 2 when the input could not be judged ([Tooling and layout](#tooling-and-layout))
50. The output for each example rota is stored under `tests/golden/` and has to match exactly ([Tooling and layout](#tooling-and-layout))
51. Text output keeps each finding on one line ([Tooling and layout](#tooling-and-layout))
52. A weekly rest option is rejected on loading unless its `period_days` is a multiple of 7 ([Configuration](#configuration))
53. Weekly rest is judged per employee and Monday week, for each week in which they start a shift ([Rules](#rules))
54. A rest counts in full for every week it overlaps ([Rules](#rules))
55. A two-week option is met if the week meets it with either neighbour ([Rules](#rules))
56. A week is a VIOLATION only if it fails the most lenient reading, with the hours as configured and all time outside the rota free ([Rules](#rules))
57. A week that passes only because of time outside the rota is NEEDS_REVIEW ([Rules](#rules))
58. The two doubts in 56 and 57 are tested one at a time ([Rules](#rules))
59. That an adult's weekly rest may come on top of daily rest is written in the rule, like the split break in 43 ([Rules](#rules))
60. The open time before a first shift or after a last one counts as one rest, however long it is ([Rules](#rules))
61. A week inside a declared period is judged only on the time the period shows ([Rules](#rules))
62. A shift that starts outside the period its rota declares makes the rota invalid, and `check` exits 2 ([Time and ages](#time-and-ages))
63. The options over two weeks apply only to an employee with `fortnightly_rest` ([Rules](#rules))
64. A week that sticks out of the period is judged as in 57, with the declared dates in place of the weeks that the rule would infer ([Rules](#rules))
65. With `fortnightly_rest`, a week is closed only if both fortnights it can belong to lie inside the period ([Rules](#rules))
66. `young_worker_hours` is IN_FORCE, which replaces 23 ([Configuration](#configuration))
67. Only shifts that start while the worker is a young worker count toward the hours cap ([Rules](#rules))
68. For the hours cap a shift counts wholly toward the date it starts on, as it does for breaks (39) ([Rules](#rules))
69. A day over 8 hours and a week over 40 are two findings, even when the long day is what takes the week over ([Rules](#rules))
70. The hours cap ignores a declared period and the open time around a rota ([Rules](#rules))
71. A weekly hours finding relies on the age limits of the first day it counts, when the worker is youngest ([Rules](#rules))
72. A generated rota is built from shift patterns that leave a margin over every limit but one ([Generated rotas](#generated-rotas))
73. Clean means no finding at all ([Generated rotas](#generated-rotas))
74. There are at least 13 hours between one shift and the next, although the law asks for 11 or 12. Superseded by 108 ([Generated rotas](#generated-rotas))
75. Each employee has at most one shift a day, and it starts and ends on the same local date ([Generated rotas](#generated-rotas))
76. All randomness comes from the `random()` method ([Generated rotas](#generated-rotas))
77. Generated JSON writes each time with its local offset, `+00:00` or `+01:00` in London ([Generated rotas](#generated-rotas))
78. The declared period runs from the first Monday to the last Sunday ([Generated rotas](#generated-rotas))
79. The generator has its own numbers and does not read `gb.yaml` ([Generated rotas](#generated-rotas))
80. A spec is rejected if the generator could not keep its promises for it ([Generated rotas](#generated-rotas))
81. The `generate` command has six parameters and a `noqa` for the limit of five in 15 ([Tooling and layout](#tooling-and-layout))
82. A case has one change from a clean rota, or none ([Cases with a known answer](#cases-with-a-known-answer))
83. The answer is every finding that `check_rota` returns for the rota, as rule, severity, employee and business date ([Cases with a known answer](#cases-with-a-known-answer))
84. `cases/limits.py` writes the Great Britain limits down a second time ([Cases with a known answer](#cases-with-a-known-answer))
85. Three kinds of case sit exactly on a limit and have a clean answer ([Cases with a known answer](#cases-with-a-known-answer))
86. Changes are made only to adults and 17-year-olds ([Cases with a known answer](#cases-with-a-known-answer))
87. A shift that is moved or made longer has to stay between 06:00 and 22:00 ([Cases with a known answer](#cases-with-a-known-answer))
88. Filling both days off gives seven working days in a row, but about a quarter of such weeks still pass the rule or need review ([Cases with a known answer](#cases-with-a-known-answer))
89. A change that also breaks a second rule is skipped and the next target is tried ([Cases with a known answer](#cases-with-a-known-answer))
90. If a base rota has no usable target, `build_cases` draws another one, up to 20 times ([Cases with a known answer](#cases-with-a-known-answer))
91. Case ids are numbers and the rota has the same id ([Cases with a known answer](#cases-with-a-known-answer))
92. The order of the cases is shuffled before they get their ids, by sorting on numbers from `random()` (76) ([Cases with a known answer](#cases-with-a-known-answer))
93. A case passes when the claims match the key exactly, in rule, employee and business date ([Scoring](#scoring))
94. An answer file holds runs, a run holds cases, and each case is read on its own ([Scoring](#scoring))
95. A claim has no severity ([Scoring](#scoring))
96. Every failed case gets one failure kind, the first that applies out of no answer, missed, false alarm, extra claims, wrong date and wrong place ([Scoring](#scoring))
97. A case without an answer fails at every level and stays out of the four verdict counts ([Scoring](#scoring))
98. Rates have a 95 percent Wilson interval, which stays between 0 and 1 and works for 0 or all of a few cases ([Scoring](#scoring))
99. pass^k is the chance that k runs of one case all pass ([Scoring](#scoring))
100. A baseline is a function from a rota to claims, so the key cannot be passed to it ([Scoring](#scoring))
101. `off_template` and `odd_details` are probes and are marked as such in the output ([Scoring](#scoring))
102. `off_template` flags every shift that the generator would not make, and seven working days in a week. Superseded by 113 ([Scoring](#scoring))
103. `odd_details` was added because `off_template` made the leak look small. Superseded by 106 ([Scoring](#scoring))
104. `score` exits 0 however poor the score is, because it did its work, and 2 if a file cannot be read or used ([Scoring](#scoring))
105. The text output shows five failed cases and prints an explanation as a quoted string on one line ([Scoring](#scoring))
106. Clean rotas cover the space that the mutations produce ([Generated rotas](#generated-rotas))
107. About one draw in ten meets its limit exactly ([Generated rotas](#generated-rotas))
108. The margin of 13 hours between two shifts is gone ([Generated rotas](#generated-rotas))
109. An adult has one to three days off in a row each week and a young worker two or three ([Generated rotas](#generated-rotas))
110. How far a `clear` case misses its limit is drawn ([Cases with a known answer](#cases-with-a-known-answer))
111. No adult in a clean rota works more than 48 hours a week ([Generated rotas](#generated-rotas))
112. A longer day may not take the week of a 17-year-old over 40 hours ([Cases with a known answer](#cases-with-a-known-answer))
113. `off_template` went away with the templates (102) ([Scoring](#scoring))
114. A test fails if the mean verdict of a probe over 40 seeds with three copies is more than 5 points above `flag_all` ([Scoring](#scoring))
115. `seven_days` finds every weekly rest case and nothing else, and this tell stays. Superseded by 223 ([Scoring](#scoring))
116. The tells are gone only as far as the probes can see ([Scoring](#scoring))
117. Inspect AI calls the model, repeats failed requests, runs several samples at once and keeps the log ([Asking a model](#asking-a-model))
118. The key never enters the dataset ([Asking a model](#asking-a-model))
119. A reply counts only if all of it is one JSON object, or one fenced block with one in it ([Asking a model](#asking-a-model))
120. The task text is built by code from the configuration on the first day of the rota, so its numbers are the ones that the checker uses ([Asking a model](#asking-a-model))
121. With `--rules given` the text states the rules, and the score shows whether a model can apply them ([Asking a model](#asking-a-model))
122. Both texts say which date to report for each rule, because the exact score would otherwise punish a model for guessing a convention (93) ([Asking a model](#asking-a-model))
123. The text describes daily rest as the time between one shift and the next ([Asking a model](#asking-a-model))
124. The text says that no work happens outside the period, and that only rest inside it counts as weekly rest ([Asking a model](#asking-a-model))
125. The rota is JSON with one shift a line, so that a model can point at one, and local times keep their offsets ([Asking a model](#asking-a-model))
126. Epoch n in Inspect is run n in the answers file ([Asking a model](#asking-a-model))
127. The answers file has token counts and the repository has no prices, which would be out of date soon ([Asking a model](#asking-a-model))
128. No API key, header or environment variable is written ([Asking a model](#asking-a-model))
129. CI has two jobs ([Tooling and layout](#tooling-and-layout))
130. The `run` command has six options as well, so it carries the second `noqa` for the limit in 15 ([Tooling and layout](#tooling-and-layout))
131. The commands of Suite B are a sub-app, `shiftproof cover` ([Covering a sick call](#covering-a-sick-call))
132. The replacement works exactly the hours of the shift that fell out, and no other shift changes ([Covering a sick call](#covering-a-sick-call))
133. An answer can give a break of 0 to 60 minutes, and a longer one is `no answer` ([Covering a sick call](#covering-a-sick-call))
134. A cover is lawful if the checker finds nothing at all, which is what clean means for a generated rota (73) ([Covering a sick call](#covering-a-sick-call))
135. The key is what the checker says, and the solver that writes it uses nothing else ([Covering a sick call](#covering-a-sick-call))
136. The buckets are `none`, `one`, `few` (two or three) and `many` (four or more), and a set has the same number of each ([Covering a sick call](#covering-a-sick-call))
137. Any colleague who can lawfully cover is a right answer, also one that a manager would not pick ([Covering a sick call](#covering-a-sick-call))
138. `null` is right only if nobody can cover ([Covering a sick call](#covering-a-sick-call))
139. The unlawful cover rate has a line of its own, because I count a cover that breaks a rule as worse than a shift left open ([Covering a sick call](#covering-a-sick-call))
140. The solver runs in the table of methods and has to pass every case ([Covering a sick call](#covering-a-sick-call))
141. There are four baselines ([Covering a sick call](#covering-a-sick-call))
142. An answers file has the same frame in both suites, with runs, tokens and `meta`, and each suite reads its own kind of entry (94) ([Covering a sick call](#covering-a-sick-call))
143. Two things that Suite A avoids can happen in a lawful cover ([Covering a sick call](#covering-a-sick-call))
144. The runner opens the model in a step of its own with `get_model`, which is public, and catches every exception from that one call ([Tooling and layout](#tooling-and-layout))
145. The loop is in `shiftproof.runner`, and what it says to the model comes from the core ([Asking a model for cover](#asking-a-model-for-cover))
146. A refusal ends the case and is never challenged, not even a wrong one ([Asking a model for cover](#asking-a-model-for-cover))
147. The feedback is what `check_rota` says about the model's own answer, in the words that `shiftproof check` prints ([Asking a model for cover](#asking-a-model-for-cover))
148. The metadata of a sample holds the sick call as it is in `cases/` ([Asking a model for cover](#asking-a-model-for-cover))
149. The answers file keeps the text of every attempt, and the last one has to be the final answer ([Asking a model for cover](#asking-a-model-for-cover))
150. The token counts include every attempt, the failed ones as well ([Asking a model for cover](#asking-a-model-for-cover))
151. A model has three attempts unless `--attempts` says otherwise ([Asking a model for cover](#asking-a-model-for-cover))
152. The rules in the text are word for word those of Suite A, and two readings follow that only Suite B needs ([Asking a model for cover](#asking-a-model-for-cover))
153. `cover run` has seven parameters and carries the third `noqa` for the limit in 15 ([Tooling and layout](#tooling-and-layout))
154. `export` and `cover export` each refuse a log of the other suite ([Asking a model for cover](#asking-a-model-for-cover))
155. The fingerprint of a set covers the names and contents of its case files, which is all that a model is shown ([Sets and comparisons](#sets-and-comparisons))
156. The manifest is a file of its own ([Sets and comparisons](#sets-and-comparisons))
157. Answers to another set are an error with exit code 2, because their score would mean nothing ([Sets and comparisons](#sets-and-comparisons))
158. `run` and `cover run` compare the case files with the manifest before they ask the model ([Sets and comparisons](#sets-and-comparisons))
159. `compare` refuses files from different sets, files without a `set` and a key without a manifest, and has no option to go on anyway ([Sets and comparisons](#sets-and-comparisons))
160. `compare` takes the key first, as `score` does, and compares the cases that both files were asked about ([Sets and comparisons](#sets-and-comparisons))
161. The interval of the difference comes from a paired bootstrap over cases with 10,000 draws, the seed 0 and the percentiles 2.5 and 97.5 ([Sets and comparisons](#sets-and-comparisons))
162. The counts call a case passed if at least half of its runs did ([Sets and comparisons](#sets-and-comparisons))
163. The verdict depends on the interval and on nothing else ([Sets and comparisons](#sets-and-comparisons))
164. The gate exits 1 only if A is clearly better ([Sets and comparisons](#sets-and-comparisons))
165. `NI` is a jurisdiction that a rota can name and that has no file ([Configuration](#configuration))
166. The Irish `minimum_working_age` has two entries ([Configuration](#configuration))
167. Three Irish entries hold figures from two Acts and start on 1 March 1998, when the second of them began ([Configuration](#configuration))
168. An entry can name one source for adults and another for young workers ([Configuration](#configuration))
169. Whether breaks in parts may add up is a parameter for each age group, `adult_parts_may_count` and `young_parts_may_count` ([Configuration](#configuration))
170. `each_stretch_may_count` makes the breaks rule look at each stretch of work after it has added up the day ([Configuration](#configuration))
171. A weekly rest option can be marked `in_doubt`, and a week that meets no other option needs review ([Configuration](#configuration))
172. `week_start` says whether a week begins on Monday or can begin on any day ([Configuration](#configuration))
173. Weeks that overlap and all lack rest are reported as one finding, as daily rest does with its windows in 33 ([Configuration](#configuration))
174. Rest in lieu has to follow the week without rest, and the rule also accepts it before (A30) ([Configuration](#configuration))
175. A young worker's hours have a `week_start` of their own ([Configuration](#configuration))
176. `results/` holds answers files and nothing else of a run ([Stored results](#stored-results))
177. A result comes with the manifest of its set and without the cases or the key ([Stored results](#stored-results))
178. No name and no file in `results/` has a date ([Stored results](#stored-results))
179. `results add` is one command for all suites and takes the suite from the manifest ([Stored results](#stored-results))
180. The name of a result is made from the model, the rules, the attempts and the prompt version, with a hyphen for every character that is not a plain letter, a digit, a dot, an underscore or a hyphen ([Stored results](#stored-results))
181. `verify` fails if the generator has changed since a result was stored, and there is no way to mark a result as old and keep it ([Stored results](#stored-results))
182. The table in the README is written by `results table --write-readme`, and a test compares it with the files ([Stored results](#stored-results))
183. Every table has the baselines and the probes of Suite A, or the baselines, the probe and the solver of Suite B, worked out on the same set at that moment ([Stored results](#stored-results))
184. The first column of the table also has the prompt version, the most attempts that were allowed, and the number of cases asked if it is not all of them ([Stored results](#stored-results))
185. The table has token counts and no prices, for the reason in 127 ([Stored results](#stored-results))
186. The code is in the package `shiftproof.results`, which does not know the command line, and its commands are in `results_cli.py` ([Stored results](#stored-results))
187. The index at the top is made from this file, and a test fails if a decision is missing from it ([Tooling and layout](#tooling-and-layout))
188. A third CI job builds the wheel, installs it in an environment outside the repository and uses it there ([Tooling and layout](#tooling-and-layout))
189. Suite C gives out a week of slots and asks who works each of them ([Filling a week](#filling-a-week))
190. A case passes if every slot is filled once, no employee has two slots that overlap, and `check_rota` finds nothing ([Filling a week](#filling-a-week))
191. One malformed assignment makes the whole answer `no answer`, and the reason names the entry, as in `assignments.2.employee_id: Field required` ([Filling a week](#filling-a-week))
192. A failed case has one kind, the first that applies of `no answer`, `unknown slot`, `slot assigned twice`, `unknown employee`, `overlap`, `incomplete` and `unlawful` ([Filling a week](#filling-a-week))
193. A team has four to eight employees, two of them 17 and the rest adults ([Filling a week](#filling-a-week))
194. The bands are `loose` below 4.75 slots for each employee, `normal` from there, and `tight` from 5.25 ([Filling a week](#filling-a-week))
195. A case has at most 40 slots, and every slot is longer than the longest break ([Filling a week](#filling-a-week))
196. The reference is the shifts that the slots were made from, with their employees and breaks ([Filling a week](#filling-a-week))
197. The ids of the employees and the order of slots that start at the same minute come from a shuffle ([Filling a week](#filling-a-week))
198. `check_employee` checks one employee of a rota and leaves the others out ([Filling a week](#filling-a-week))
199. There are four baselines and two probes ([Filling a week](#filling-a-week))
200. `roster score` reads the cases next to the key ([Filling a week](#filling-a-week))
201. `results add`, `results verify` and `results table` refuse Suite C for now, with one line and exit code 2. Superseded by 212 ([Filling a week](#filling-a-week))
202. An answer can pass with an adult who works more than 48 hours in the week ([Filling a week](#filling-a-week))
203. `shiftproof roster` has `build`, `score` and `baselines`, with the options that they have in `shiftproof cover` ([Filling a week](#filling-a-week))
204. The task text says that a lawful assignment of every slot exists ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
205. Every answer that does not pass gets feedback, a lawful one with an empty slot as well ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
206. The feedback holds only what is wrong with the model's own answer ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
207. The overlaps and the findings in a message each stop after 20 lines, with a last line such as `and 7 more` ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
208. The report has the pass rate, the lawful rate and the coverage for the first and for the final attempt ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
209. Suites B and C share the loop, the export of its log, the reading of attempts and the lines of the report about them ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
210. The rules in the text are word for word those of Suite B, with both readings of 152 ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
211. `shiftproof roster` also has `run`, `export` and `compare`, with the options that they have in `shiftproof cover`, and `score` takes prices ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
212. Results of Suite C are kept, verified and shown like those of the others, and the refusal of 201 is gone ([Asking a model to fill a week](#asking-a-model-to-fill-a-week))
213. `roster run` has the same seven parameters and carries the fourth `noqa` for the limit in 15 ([Tooling and layout](#tooling-and-layout))
214. `--dry-run` builds the real prompts and calls nothing ([Announcing a run](#announcing-a-run))
215. Tokens are estimated as characters / 2, and no tokenizer is used ([Announcing a run](#announcing-a-run))
216. The sizes of an answer and of a feedback message are guesses, 600 and 300 tokens, and can be set with `--assume-answer-tokens` and `--assume-feedback-tokens` ([Announcing a run](#announcing-a-run))
217. The dry run shows a cost only if it is given both prices, and none is stored (127) ([Announcing a run](#announcing-a-run))
218. With the options of the dry run, `run` has ten parameters and `cover run` and `roster run` have twelve ([Tooling and layout](#tooling-and-layout))
219. `docs/METHOD.md` claims only what the repository can back ([Tooling and layout](#tooling-and-layout))
220. Stumps are also judged by how often they rank a violation above a lawful case ([Scoring](#scoring))
221. The scripts for the measurements that `docs/METHOD.md` rests on are in `experiments/`, outside the package ([Tooling and layout](#tooling-and-layout))
222. An experiment reports what it measured and does not judge it ([Tooling and layout](#tooling-and-layout))
223. Some lawful cases have a week of seven working days as well ([Cases with a known answer](#cases-with-a-known-answer))
224. A break that is too short comes from another shift of the same rota ([Cases with a known answer](#cases-with-a-known-answer))
225. A lawful case starts from a base rota that a violation would have fitted as well ([Cases with a known answer](#cases-with-a-known-answer))
226. Three small traces are left in the cases, and I kept them ([Cases with a known answer](#cases-with-a-known-answer))
227. A change to what a set contains comes before the results that use it ([Stored results](#stored-results))
228. Tests check the links, ids and commands that the documents give ([Tooling and layout](#tooling-and-layout))
229. A test builds the wheel and looks at the files in it ([Tooling and layout](#tooling-and-layout))
230. The package job uses each suite once ([Tooling and layout](#tooling-and-layout))
231. `--max-tokens` ends each answer after that many tokens, and it has no default ([Asking a model](#asking-a-model))
232. A run records four settings, `--max-tokens`, `--reasoning-effort`, `--temperature` and `--sampling-seed`, and only those that were given ([Asking a model](#asking-a-model))
233. `--max-connections` limits how many requests are open at once, and it is no setting ([Asking a model](#asking-a-model))
234. The prompts give the weekday of every shift and slot, and with that all three are at version 2 ([Asking a model](#asking-a-model))
<!-- index:end -->

## Time and ages

**4.** Shift and finding times are stored with a fixed UTC offset. Python compares times that share a zone by wall clock, which miscounts across clock changes.

**5.** A shift may start the instant another ends, so back-to-back shifts do not overlap.

**6.** Time zone names must appear in the IANA list. Looking a name up with `ZoneInfo` alone would let the wrong case through on some filesystems.

**7.** `tzdata` is not a dependency, to keep the runtime dependencies minimal. The cost is that a system without a time zone database, such as Windows, is not supported yet.

**8.** An unpaid break must be shorter than its shift. Otherwise a shift could have zero or negative working time, and a rota could hide hours that way.

**17.** Age bands are dated, sourced entries like the rule parameters, since they are legal figures too.

**22.** `minimum_working_age` is 16 and UNVERIFIED. Compulsory school age ends on a date, and no single age matches that exactly.

**25.** A 29 February birthday falls on 1 March in other years. This is one consistent choice, and A5 notes that it has not been checked against statute.

**37.** The upper age limit for young workers and the minimum working age used to be a single entry, which was UNVERIFIED as a whole. They are now separate. The Regulations state 18, so that entry is IN_FORCE. The age of 16 only approximates the end of compulsory school age, so that one stays UNVERIFIED.

**62.** A shift that starts outside the period its rota declares makes the rota invalid, and `check` exits 2. The rota contradicts itself, and the code cannot tell whether the shift or the period is wrong. A finding would not fit, because it has to cite a law and none is broken. Only the start counts, so a night shift on the last day may run past midnight.

## Configuration

**11.** Jurisdiction configuration is a read-only mapping for now, and its schema will be designed with the first rules. Superseded by 26.

**18.** Breaks are a list of thresholds. Section 12 of Ireland's Organisation of Working Time Act 1997, as enacted, sets two, and adding Ireland must not need code. It did need some, see 168 to 175.

**19.** Weekly rest is a list of alternatives, each a number of rest periods within a window. Regulation 11 allows two 24 hour periods per fortnight as well as one of 48.

**20.** Young worker hour caps have no adult values. They apply to young workers only.

**21.** A jurisdiction file names itself with any two-letter code. The tests load a fictional one, ZZ, to prove that the loader is not tied to Great Britain. Employees stay limited to the known codes.

**23.** Young worker hours are UNVERIFIED. The caps of 8 and 40 match GOV.UK, but no page that was opened states the start date. Superseded by 66.

**24.** Weekly rest cites a copy of the Regulations as made, because GOV.UK omits one adult option.

**26.** Rules receive a `ResolvedConfig` in place of the mapping in 11, so parameters arrive typed, dated and sourced.

**27.** `config` prints the resolved model as YAML. That way a new parameter group needs no formatting code.

**28.** `config` requires `--as-of`, so its output never depends on the day the command runs.

**46.** `check` uses the parameters in force on the first business date in the rota, and `--as-of` replaces that date. With today's date as the default, a saved rota could get a different result next year although nobody had touched it. `config` has no rota to take a date from, so there the option stays required (28).

**47.** One date covers the whole rota. Picking parameters day by day would follow a change in the law more closely. But the 24 hours that daily rest looks at can start under one set of figures and end under another, and each rule would then have to say which set wins. A15 records the cost.

**48.** An employee whose jurisdiction has no configuration file stops the whole check, and the error names the jurisdiction. If that employee were left out, `no findings` could describe someone nobody had judged. A rota with no shifts is the exception. It has nothing to judge, so no configuration is loaded for it.

**52.** A weekly rest option is rejected on loading unless its `period_days` is a multiple of 7. The rule judges whole weeks, so a period of 10 days would load and then mean nothing.

**66.** `young_worker_hours` is IN_FORCE, which replaces 23. Regulation 5A on legislation.gov.uk states both limits, and a note under it gives 6 April 2003 as the start. The site returns empty pages to automated requests, so I opened it in a browser and the entry was checked against screenshots. LEGAL_SOURCES.md says which pages were opened and which were not.

**165.** `NI` is a jurisdiction that a rota can name and that has no file. Ireland was the example of a missing configuration in the tests until it got a file. Northern Ireland has working time regulations of its own, which I have not read (A3). Without the code, a rota that names it would be rejected as malformed.

**166.** The Irish `minimum_working_age` has two entries. The one from 5 July 2002 is IN_FORCE, because the Act itself says 16. The one before it is UNVERIFIED, because the limit then depended on a school-leaving age that I did not look up. This makes Irish findings for 16-year-olds a VIOLATION, unlike the British ones in 38.

**167.** Three Irish entries hold figures from two Acts and start on 1 March 1998, when the second of them began. The figures for young workers had applied since January 1997. Splitting the entries by age would only help with rotas from those fourteen months.

**168.** An entry can name one source for adults and another for young workers. Ireland has the rest and breaks of the two groups in two Acts. With one source per entry, a 17-year-old's finding cited the Act for adults, or both. A second entry would not have helped, because `resolve` picks one per group. The change is in the schema and in `rules/support.py`, which now asks an entry for the source that fits the worker's age. An entry with a single source answers with that one for both ages, so `gb.yaml` stays as it is.

**169.** Whether breaks in parts may add up is a parameter for each age group, `adult_parts_may_count` and `young_parts_may_count`. The rule used to say yes for young workers and no for adults, which is regulation 12 written into code (43). Irish law reads the other way round for both (A26). The defaults are the old behaviour. A flag on each threshold would be more exact. It would show that three breaks of 10 minutes do not even make the 15, which a flag for the whole group leaves as a NEEDS_REVIEW. But then `gb.yaml` would have had to change to keep its results.

**170.** `each_stretch_may_count` makes the breaks rule look at each stretch of work after it has added up the day. No number could say this, because the rule only ever compared daily totals. A long gap in the middle of an Irish day hid a morning of five hours without a break, and a second shift could make a finding disappear. What a stretch adds is always a NEEDS_REVIEW (A27). It is off by default, since regulation 12 speaks of daily working time.

**171.** A weekly rest option can be marked `in_doubt`, and a week that meets no other option needs review. The Irish Act lets a young worker's two days fall apart if consecutive days are not practicable (A28). Leaving that option out made such a week a VIOLATION, and adding it as a normal option would have let it pass without a finding. The code is in `rest_readings.py`. Only the lenient reading may use an option in doubt, and only with rests that lie inside the week. My first version let such a rest reach over the edge of the week, and then six days of work in every seven passed as two days off.

**172.** `week_start` says whether a week begins on Monday or can begin on any day. This is the largest change that Ireland needed. The rule knew only Monday weeks, which is regulation 11, and seven days of work in a row were a VIOLATION in a country where they can be lawful (A29). Trying Mondays alone and marking the result as doubtful would have been less code. But nine days from a Wednesday would then pass while seven from a Monday need review, and nothing in Irish law tells the two apart.

**173.** Weeks that overlap and all lack rest are reported as one finding, as daily rest does with its windows in 33. Fifteen days in a row contain seven such weeks, and seven findings for one stretch of work would be noise. With Monday weeks nothing overlaps, so Great Britain keeps one finding for each week.

**174.** Rest in lieu has to follow the week without rest, and the rule also accepts it before (A30). I left that as it is. It matters only for an employee with `fortnightly_rest`, and it can only hide a finding.

**175.** A young worker's hours have a `week_start` of their own. I first wanted to record the difference and leave the rule alone, since adding up Monday weeks can only miss something. But the Irish Act defines a week as any seven days in a row, and a 17-year-old with 56 hours in seven days passed. One such week is enough for a VIOLATION, unlike the weekly rest in 172, because here the Act settles how to count.

## Rules

**3.** Domain models are immutable and reject unknown fields. A validated rota stays valid, and a misspelt key fails instead of silently taking a default.

**10.** Findings sort by business date, employee, rule and span, then by serialised form, so ties can never depend on which rule ran first.

**12.** The registry holds one instance of each rule class. Rules take no constructor arguments and receive configuration through `check`.

**30.** Daily rest looks at the 24 hours from every shift start and merges failing windows that overlap. One short rest can sit in several windows, and merging means it is reported once. The reading of the law is in A6 to A10.

**31.** Daily rest windows that only touch stay separate, because a window excludes its end. Someone who works a 14 hour shift at the same time every day gets one finding per day.

**32.** A CHILD is skipped shift by shift. An employee who reaches the minimum working age part way through a rota is judged from that day.

**33.** A merged finding takes its date, required hours and severity from its first window. If the worker turns 18 inside it, that window is the stricter one.

**34.** A daily rest finding for a young worker is NEEDS_REVIEW while the age bands are UNVERIFIED, because a wrong band could undo it. An adult's is not affected, because adults need the least rest. Superseded by 38.

**35.** `rules/__init__.py` imports every rule module. Rules register on import, and one left out would never run.

**36.** The helpers that build a finding take a `SourcedEntry` protocol and an `Occurrence` value. While they took `Any` and `**details`, mypy could not check a single call. Since 168 the first of the two is a `CitedEntry`, and the protocol is gone.

**38.** A daily rest finding for a 17-year-old is a VIOLATION, and one for a 16-year-old is NEEDS_REVIEW. This replaces 34. Everyone in Great Britain has passed school-leaving age by 17, but a 16-year-old may not have. An adult's finding depends on neither age limit, because adults need the least rest. Merged findings still follow 33, so one that starts while the worker is 16 stays NEEDS_REVIEW even if they turn 17 inside it.

**39.** Breaks are judged per employee and business date. Two shifts of 3h30 on one day are 7 hours of daily working time, and judging each shift alone would miss that. A shift past midnight stays whole. Splitting it at midnight would follow the letter of regulation 2(1), but a 7 hour night shift with no break would then pass (A12).

**40.** When a day exceeds several break thresholds, the longest break among them is required. Great Britain has one threshold for each age group, and Ireland has two for adults.

**41.** Only the longest single break is compared with the requirement. Two breaks of 10 minutes are not a break of 20, because regulation 12 asks for an uninterrupted period.

**42.** Time off between two shifts on the same business date counts as a break. Without this, a split shift with an hour off in the middle would be reported as having none. The harness is an answer key, so a false violation costs more than a missed one.

**43.** A young worker whose breaks are long enough only when added together gets NEEDS_REVIEW, although every entry behind the finding is IN_FORCE. Regulation 12(4) asks for a consecutive break "if possible". `build_finding` takes `in_doubt` for this, because severity otherwise follows only the status of the entries. That a young worker's break may be split is written in the rule, so a country that forbids it would need a new configuration field. Superseded by 169 for the last sentence.

**53.** Weekly rest is judged per employee and Monday week, for each week in which they start a shift. Daily rest looks at the 24 hours from every shift start (30), because regulation 10 does not say when its period begins. Regulation 11(6) does say, so I did not use a rolling window here.

**54.** A rest counts in full for every week it overlaps. Cutting it at Sunday midnight is closer to the letter of regulation 11, but a young worker who is off every Sunday and Monday would then fall short of 48 hours every week (A17). A false violation costs more than a missed one (42).

**55.** A two-week option is met if the week meets it with either neighbour. Fixing one pairing would report rotas that are lawful under the other (A18). Two rests have to be two separate stretches, so 40 hours off once is not two rests of 24.

**56.** A week is a VIOLATION only if it fails the most lenient reading, with the hours as configured and all time outside the rota free. An adult who has 24 hours but not 35 gets NEEDS_REVIEW. Reporting that as a VIOLATION would ignore the reasons for which regulation 11(7) lets weekly and daily rest overlap (A19). Superseded by 61 where it counts time outside a declared period as free.

**57.** A week that passes only because of time outside the rota is NEEDS_REVIEW. When I treated that time as simply free, seven shifts from Monday to Sunday gave no finding, and an adult's rota needed about three weeks of shifts to get one. Counting it as work would report a VIOLATION although the next week may hold 48 hours of rest. The cost is that removing a shift can add a NEEDS_REVIEW, because the rota may then cover fewer weeks. It does not add a VIOLATION in Great Britain, which a test checks on random rotas. Superseded by 61 and 64 for a rota that declares a period.

**58.** The two doubts in 56 and 57 are tested one at a time. A one-week rota from Monday to Saturday, 09:00 to 17:00, shows 31 hours of rest at its end. That is enough for 24 and short of 35, so testing both together would mark an ordinary week for review. Superseded by 61 for a week inside a declared period, where these 31 hours are marked for review.

**59.** That an adult's weekly rest may come on top of daily rest is written in the rule, like the split break in 43. A country with another arrangement would need a new configuration field. Ireland has the same one, in section 13(2) and (4) of its 1997 Act.

**60.** The open time before a first shift or after a last one counts as one rest, however long it is. In Great Britain this changes nothing, because one long rest meets the 48 hour option. A country that offers only two rests of 24 hours could get a VIOLATION at the edge of a rota, so this has to be settled before one is added. Ireland does not raise the question, because two rests of 24 hours in a row are allowed there and its file lists the 48 hours as well.

**61.** A week inside a declared period is judged only on the time the period shows. Until a rota could say which dates it covers, seven days in a row in a one-week rota was a NEEDS_REVIEW and `check` exited 0, which is too weak for an answer key. The cost is at the edges, where a rest is cut (A21). A 17-year-old who is off every Sunday and Monday has 64 hours of rest each time, but a one-week period cuts that to 33 and gives a VIOLATION. With a two-week period both weeks pass. Removing a shift from a rota with a period adds no finding, unless it changes the age at which a week is judged. A test checks this on random rotas, with workers whose age group stays the same.

**63.** The options over two weeks apply only to an employee with `fortnightly_rest`. Regulation 11(2) leaves that choice to the employer, and trying both arrangements for everyone let seven days in a row pass whenever a week next to them had 48 hours off. The cost is a false VIOLATION when an employer made the choice and the rota does not say so, which is the more expensive mistake (42).

**64.** A week that sticks out of the period is judged as in 57, with the declared dates in place of the weeks that the rule would infer. Closing it as well would report a VIOLATION for a period that starts on a Wednesday, although the worker may have been off on Monday and Tuesday. Skipping the week would hide it, and nothing in the output would say so.

**65.** With `fortnightly_rest`, a week is closed only if both fortnights it can belong to lie inside the period. An adult who works 09:00 to 17:00 every day therefore gets a NEEDS_REVIEW for each week of a two-week period, and the first VIOLATION comes in the middle of a three-week one. Judging the week alone would ignore 48 hours of rest that the employer may have given in the week before. The cost is that the open time also hides the doubt about the 11 hours. In a one-week period, an adult with 31 hours of rest gets no finding with the flag and a NEEDS_REVIEW without it.

**67.** Only shifts that start while the worker is a young worker count toward the hours cap. Weekly rest takes one age for the whole week, because a rest cannot be divided between days. Hours can, and counting those worked after an 18th birthday would report time that regulation 5A does not limit. The cost is that 40 hours before the birthday and 20 after it pass.

**68.** For the hours cap a shift counts wholly toward the date it starts on, as it does for breaks (39). Splitting it at midnight would follow regulation 2(1) more closely, but the same night shift would then have one working time under breaks and another here. A12 has an example of a long day that this hides.

**69.** A day over 8 hours and a week over 40 are two findings, even when the long day is what takes the week over. Each limit can be broken without the other, and shortening the day may still leave the week too long.

**70.** The hours cap ignores a declared period and the open time around a rota. Hours worked outside the rota can only add to a total, so one that is over the limit stays over it whatever else the worker did. A week that is only partly shown can still pass with too few hours counted, which is the general limit in A9.

**71.** A weekly hours finding relies on the age limits of the first day it counts, when the worker is youngest. If any of its hours were worked at 16 it is NEEDS_REVIEW (38), even if the hours at 17 alone are over 40.

## Generated rotas

**72.** A generated rota is built from shift patterns that leave a margin over every limit but one. The break is exactly the 30 minutes that a young worker must have. Drawing rotas at random until one passes would be simpler, but then the checker would define what a clean rota is and could not be tested by one. The weakness is that I wrote the generator and the rules from the same reading of the law, so a misreading would be in both and the rota would still pass. The tests also check gaps, days off, hours and ages without calling a rule, which reduces that risk and does not remove it. Superseded by 106 and 107 where it speaks of patterns and margins.

**73.** Clean means no finding at all. A rota with a NEEDS_REVIEW needs a person to decide, so it cannot be a test case with a known answer.

**74.** There are at least 13 hours between one shift and the next, although the law asks for 11 or 12. Daily rest accepts one long rest anywhere in the 24 hours from a shift start and can pass a short night (A7). GOV.UK describes the rest as time between working days. A gap of 13 hours satisfies both readings with an hour to spare. The cost is that generated rotas never come near the limit, so they say nothing about how the rule behaves there. Superseded by 108.

**75.** Each employee has at most one shift a day, and it starts and ends on the same local date. Night shifts and split shifts depend on choices that a reader could dispute (A12, A13), and a rota with a known answer should not rest on them. The cases built from these rotas leave them out as well (87).

**76.** All randomness comes from the `random()` method. Python documents that it keeps its sequence for a given seed, and gives no such promise for `choice`, `shuffle` or `randrange`. A golden file has to match on every version that CI runs.

**77.** Generated JSON writes each time with its local offset, `+00:00` or `+01:00` in London. The files in `examples/rotas/` use `Z`, which is the same moment in winter but hides that the rota follows a local clock. Pydantic also writes `Z`, so rotas have a writer of their own.

**78.** The declared period runs from the first Monday to the last Sunday. No week can then stick out of it (64), and weekly rest never depends on a day the rota does not show.

**79.** The generator has its own numbers and does not read `gb.yaml`. If it took its limits from the configuration, a wrong figure there would change the rota and the check together. When a limit moves past a margin, the tests fail and the patterns have to be looked at again. Superseded by 107 for the numbers, which now come from `cases/limits.py`.

**80.** A spec is rejected if the generator could not keep its promises for it. Adults are born in 1990, so a start before 2009 could give an adult of 17. Negative seeds are rejected because Python drops the sign, and seeds 7 and -7 would give the same shifts under two ids.

**106.** Clean rotas cover the space that the mutations produce. Shifts used to come from nine templates on a grid of half hours, so anything off the grid was the work of a mutation, and a probe got 98 percent of the verdicts right without knowing a rule (103). Start, length and break are now drawn by the minute, with 3 to 9h30 of work for an adult and 3 to 8 hours for a young worker. A mutation that fills a day off draws the shift with the same function. The cost is that a clean rota no longer looks like one a manager would write. A shift from 08:37 to 12:45 is ordinary in it.

**107.** About one draw in ten meets its limit exactly. This goes for the gap between two working days, for a break that is due, and for a young worker's day of 8 hours. Otherwise every gap of exactly 11 hours would come from a `just_enough` case. Daily rest decides the start of only about one shift in three, so the chance is three in ten there, and in 600 rotas 9.8 percent of the gaps were exact. The minimums come from `cases/limits.py`, which is still a copy and not read from the configuration (84).

**108.** The margin of 13 hours between two shifts is gone. It was there because daily rest accepts a long rest anywhere in the 24 hours from a shift start, which can pass a short night (74). With one shift a day, a gap of exactly 11 hours, or 12 for a young worker, is itself the rest between two working days, so both readings pass. The generator keeps every shift at 3 hours of work or more. With shorter ones an adult could work from 20:00 to 22:00 and from 06:00 to 08:00 and still have 12 hours off before 20:00, and a gap of 8 hours would be no violation.

**109.** An adult has one to three days off in a row each week and a young worker two or three. The rest around a single day off is at least 36 hours, because an adult's 24 hours may have to come on top of 11 hours of daily rest (A19). A single day off is never a Monday or a Sunday. The rest could then reach past the edge of the rota, where it does not count (A21). The start of the next shift is drawn after that rest, so no rota has to be thrown away.

**111.** No adult in a clean rota works more than 48 hours a week. [GOV.UK](https://www.gov.uk/maximum-weekly-working-hours) gives that limit as an average, normally over 17 weeks, and no rule here checks it. Every employee is written down as not opted out of it, so six days of 9h30 would leave a clean answer open to dispute. In a week of six working days nobody works more than 8 hours a day. A mutation that shortens a break adds up to 45 minutes to the week and does not look at this limit. Since 223 a lawful case can go past it. The two days off that are filled are drawn without the limit, and in 47 of the 180 such cases of seeds 0 to 99 with three copies an adult works more than 48 hours that week, up to 57.7. That is 47 of 1,200 lawful cases. Their answers stand, because the text names four rules and this is none of them, but they are open to the dispute that the limit was there to avoid. The cases have not been changed for it.

## Cases with a known answer

**82.** A case has one change from a clean rota, or none. With two faults in a rota, an agent that finds one of them would be neither right nor wrong. Cases with several faults can be added once single ones are scored.

**83.** The answer is every finding that `check_rota` returns for the rota, as rule, severity, employee and business date. A list of only the intended finding would count a second, true finding by an agent as a false alarm. Messages, spans and citations are left out, because an agent cannot be expected to word them the same way.

**84.** `cases/limits.py` writes the Great Britain limits down a second time. If the cases read them from `gb.yaml`, a wrong figure there would move the case and the check of it together, and they would still agree (79). A test compares the two copies, so a change to either one fails until someone has looked at both.

**85.** Three kinds of case sit exactly on a limit and have a clean answer. Without them every shift at an odd time such as 08:59 would be part of a breach, and an agent could score well by flagging whatever looks unusual. The one for breaks exists only for adults. A generated break is 30 minutes, which is already the exact minimum at 17, so there is nothing to change. They stop a crude shortcut, and a careful one still gets through (103). Superseded by 110 for the break at 17.

**86.** Changes are made only to adults and 17-year-olds. Every finding for a 16-year-old is NEEDS_REVIEW while the minimum working age is UNVERIFIED (38), and an answer that leaves the decision to a person is another kind of case. The 16-year-old stays in every rota with clean shifts.

**87.** A shift that is moved or made longer has to stay between 06:00 and 22:00. [Acas](https://www.acas.org.uk/young-workers-and-work-experience) and [GOV.UK](https://www.gov.uk/night-working-hours) say that under-18s usually cannot work from 22:00 to 06:00, and no rule here checks that (A22). Without the window, a 17-year-old's shift made longer to 22:30 would have a clean answer although it may be unlawful. Adults have the same window, so no case contains night work. The cost is variety. A gap of 8 hours fits only between a shift that ends at 22:00 and one that starts at 06:00.

**88.** Filling both days off gives seven working days in a row, but about a quarter of such weeks still pass the rule or need review. If the Monday after is free, the rest that starts on Sunday counts for both weeks (A17). An adult who finishes at 11:00 and starts at 14:00 the next day has 27 hours off between two working days. A week is therefore used only if it has two days off and filling them leaves no rest of 24 hours, or 48 at 17. Since 106 the times vary more, and 45 percent of an adult's filled weeks and 18 percent of a 17-year-old's are passed over for that reason.

**89.** A change that also breaks a second rule is skipped and the next target is tried. If the rule it aims at gives any answer other than the expected one, building stops with an error that shows both answers. Trying the next target there would hide a mistake in the mutation or in the rule.

**90.** If a base rota has no usable target, `build_cases` draws another one, up to 20 times. In 75 of 2,000 base rotas no day of the 17-year-old could be made 45 minutes too long without breaking another rule, and four other mutations have gaps too. Stopping at the first would make about one seed in three fail with three copies. `mutate`, which works on one given rota, raises the error at once. Superseded by 112 for the numbers and by 223 for the 20.

**91.** Case ids are numbers and the rota has the same id. The id of a generated rota holds its seed, which is enough to rebuild the clean rota and compare. The shifts of a changed rota are sorted like those of a generated one, because a shift added at the end of the file would stand out.

**92.** The order of the cases is shuffled before they get their ids, by sorting on numbers from `random()` (76). `Random.shuffle` would be shorter, but Python does not promise that it stays the same between versions.

**110.** How far a `clear` case misses its limit is drawn. A gap is 1 to 4 hours too short, a break lacks between 5 minutes and all of its minutes, and a day is 15 to 90 minutes too long. A fixed 8h45 was a tell of its own. An adult's gap is never the full 4 hours short, because 8 hours is the least that fits between 22:00 and 06:00 (87). A clean shift can already sit at its limit, so a mutation is passed over if it would change nothing. A break at 17 can now be cut to exactly 30 minutes as well. Superseded by 224 for how a break gets shorter.

**112.** A longer day may not take the week of a 17-year-old over 40 hours. That would be a second finding of the same rule, which looks like a disagreement and stops the build (89). No changed shift has more than 9h30 of work, the most that an adult has in a clean rota. Of 2,000 base rotas, 234 have no usable target for weekly rest and 102 none for a clear gap, and another one is drawn as before (90). This used to say 227 and 186. The code of that time gives 226 and 97 in a new count, so I cannot explain the 186.

**223.** Some lawful cases have a week of seven working days as well. Such a week used to mean a violation every time (115), and nobody even had to count to seven to see it. In a base rota the number of shifts, plus the weeks with four of them, minus the weeks with six, is always 60. One week of seven makes it 62, however the days off are filled. With a chance of four in seven, a copy now replaces one of its three cases at a limit by a lawful week of seven days. One lawful case in seven then has such a week, the same share as among the violations. The two days off are filled as they are in a violation, but in a week with at least 48 hours off right before or after it. That rest counts for both weeks (A17) and is enough at any age, also where an adult's 24 hours come on top of daily rest (A19). The case has a margin of its own, `plenty`, because it is not near a limit. A copy still has 11 cases, seven of them with a violation. How many cases of each kind at a limit a set has now depends on the seed. Two base rotas in three have no such week, so up to 100 are drawn for a case where it used to be 20 (90).

**224.** A break that is too short comes from another shift of the same rota. The two shifts swap their breaks. When a break was only cut, the rota had one more short break than a clean one, and stumps found the 19 minutes that `just_under` had added and the 20 of `just_enough`. After a swap the rota has the same breaks as before, and only their places say that something is wrong. The other shift has to stay one that the generator could have drawn with the longer break, so it is never at fault. I still count this as one change (82), because only one of the two shifts can be in the answer. A `clear` break now takes its length from the rota, where 110 drew it. In 1,200 such cases, 21 percent have no break at all, up from 4. The swap also moves cases towards the 17-year-old, because a break of 29 minutes is more common in these rotas than one of 19. Of the `just_under` cases 64 percent are about them, up from 25. One base rota in five has no break that fits such a case, and then another one is drawn (90).

**225.** A lawful case starts from a base rota that a violation would have fitted as well. A `just_under` break needs a rota with a break of 19 or 29 minutes in it, so 88 percent of those cases had one of 29 minutes, against 72 percent of the lawful cases. After 223 and 224 this was the largest difference left in the 29,700 cases that I looked at. For a clean case and for a case at a limit, one of the six violations past a limit is now drawn first. Base rotas are then passed over until one has a target for it. In as many new cases, 86.2 percent of the violations and 86.7 percent of the lawful cases have a break of 19 or 29 minutes. Before it was 86.1 and 83.8. This matches a share as 107 did, and it does so by choosing among clean rotas. No rota gets anything that the generator did not write, and a clean case is still an untouched rota.

**226.** Three small traces are left in the cases, and I kept them. Someone with a lawful week of seven days never works six in the other week, because the long rest lies there. A clear `young_hours` case gives a 17-year-old a long shift that the rota did not have before. A short gap comes from an earlier start. In 69,300 cases a violation has more weeks of six shifts than a lawful case 51.4 percent of the time, more shifts over 8h45 50.7 percent and more starts before 08:00 50.5 percent. A tie counts as half, and chance gives 49.6 to 50.4. In the 9,900 cases of [single_features.py](../experiments/single_features.py) it is 51.3 percent for the weeks of six shifts, 50.4 for the long shifts and 50.2 for the early starts, and chance gives 48.8 to 51.2. Hiding the last two would take a swap of whole shifts between two people. I tried that, and the stumps ranked the cases no differently. I looked for all these tells in the sets of seeds 300 to 1199 and judged each fix on seeds 2000 to 3199. The stumps were asked about the default seeds only before the first fix and after the last.

## Scoring

**93.** A case passes when the claims match the key exactly, in rule, employee and business date. A vague answer sends someone to check a whole rota again, so it does not count as correct. This is known to be unfair in one way. A daily rest finding is dated to the shift before the short gap, and an agent that names the later day has understood the problem. The located level leaves the date out and shows how many failures are of that kind. An agent will have to be told the convention, and the task text now does so (122).

**94.** An answer file holds runs, a run holds cases, and each case is read on its own. An entry that does not validate becomes a case without an answer, with the reason. Models often return something malformed, and one bad entry must not cost the other 32. Unknown fields are errors here as in every other model (3). The frame around the cases is written by code, so a mistake in it refuses the file.

**95.** A claim has no severity. Every answer in the key is a VIOLATION or nothing, so there is nothing to tell apart yet. A key with a NEEDS_REVIEW in it is refused, because a claim would be scored as if it had said VIOLATION.

**96.** Every failed case gets one failure kind, the first that applies out of no answer, missed, false alarm, extra claims, wrong date and wrong place. A claim on the wrong date next to one about another employee is a wrong date, because the right rule and employee are in it.

**97.** A case without an answer fails at every level and stays out of the four verdict counts. Precision, recall and the false positive rate then describe only what the agent did say. If such a case counted as a clean verdict, an agent could lower its false positive rate by returning something unreadable.

**98.** Rates have a 95 percent Wilson interval, which stays between 0 and 1 and works for 0 or all of a few cases. For all runs together it rests on the number of cases, because asking about the same rota again says nothing about other rotas. Counting every attempt gives a narrower interval that claims too much. I simulated an agent with a true rate of 70 percent that gives the same answers to 33 cases in all of five runs. An interval on the 165 attempts held the true rate 66 percent of the time, and one on the 33 cases 97 percent, as measured by [interval_coverage.py](../experiments/interval_coverage.py). The cost is an interval that is wider than it has to be when the runs differ a lot.

**99.** pass^k is the chance that k runs of one case all pass. It is estimated from all choices of k runs, because raising a case's own pass rate to the power k comes out too high on average. It is shown without an interval. Its values for different k come from the same runs, and I know no simple interval for it that I would trust with a few dozen cases.

**100.** A baseline is a function from a rota to claims, so the key cannot be passed to it. The tests hold the measured numbers as literals. A change to the generator or the mutations that moves them has to be explained.

**101.** `off_template` and `odd_details` are probes and are marked as such in the output. They use what only the author of the cases knows, so an agent should not be compared with them. They answer whether a set gives itself away. Superseded by 113 for the list of probes.

**102.** `off_template` flags every shift that the generator would not make, and seven working days in a week. On seed 1 with three copies it gets 24 of 33 verdicts right, and `flag_all` gets 21. The difference is the three rotas that nothing touched. Superseded by 113.

**103.** `odd_details` was added because `off_template` made the leak look small. It looks for times off the half hour, a break other than 0, 20 or 30 minutes, a start at 06:00, a shift over 4 hours without a break, and seven working days. It compares no gap, age or legal limit, and it gets all 33 verdicts right. Over 150 seeds it gets 98 percent. Until clean rotas look as irregular as changed ones, a verdict score does not show that an agent knows the rules. Superseded by 106, which closes this leak.

**104.** `score` exits 0 however poor the score is, because it did its work, and 2 if a file cannot be read or used. A gate that fails a build on a low score will be a command of its own. An answer to a case that is not in the key is reported and not scored. Answers to another set cannot be noticed, because every set has the same neutral ids (91). Superseded by 157 for the last sentence and by 164 for the gate.

**105.** The text output shows five failed cases and prints an explanation as a quoted string on one line. The explanation comes from a model, and a line break in it could otherwise pass for a line of the report. The JSON output has everything.

**113.** `off_template` went away with the templates (102). `odd_details` stays as it was, without the count of working days, and now flags every rota. Because it says yes to so much, `long_shifts`, `odd_breaks`, `late_ends` and `many_shifts` each look at one feature and flag a rota only if it has more of it than usual. I chose the cut-offs on 19,800 cases, where they separate violations from the rest best. Those cases were from before 223, and the cut-offs have not been chosen again. `one_rule` names a single rule in a single place, so it could reach a located score if a feature gave the rule away.

**114.** A test fails if the mean verdict of a probe over 40 seeds with three copies is more than 5 points above `flag_all`. The standard error of such a mean is at most about 1.5 points, so chance alone does not reach 5. The number is weaker than it looks. A probe that flags 60 percent of the violations and 30 percent of the other cases has a real tell and only ties with `flag_all`. I therefore also compare those two shares. Before 223 they were 14 points apart for `seven_days` and 9 for `odd_breaks`. Now the largest difference is 3 points, for `late_ends`. A `just_under` case leaves an adult a break of 19 minutes, and 42.5 percent of the lawful cases have such a break too. [probe_shares.py](../experiments/probe_shares.py) measures all three numbers. A second test fails if the two shares of a probe are more than 10 points apart in either direction. It would have caught `seven_days` and missed `odd_breaks`. The standard error of such a difference is at most about 3 points. The test also stops any probe but `seven_days` from locating more than 5 points above `null`.

**115.** `seven_days` finds every weekly rest case and nothing else, and this tell stays. In these sets seven working days in a week always mean a violation, so counting them comes close to applying the rule. It is not quite the rule. A rest across Sunday midnight counts for both weeks (A17), so someone who works from Monday to Sunday and has the next Monday off can be within the law. The generator makes no such week. Adding one would remove this tell. Superseded by 223.

**116.** The tells are gone only as far as the probes can see. As a harder test I trained boosted decision stumps on 95 surface features of 9,900 cases, and on 9,900 others they got 63.6 percent of the verdicts right, the same as `flag_all`. They were given no feature that joins two numbers of one shift. A break under 20 minutes in a shift over 6h20 is a violation whatever the script calls it, so a program that is shown enough answers can learn that rule from the surface. [stumps.py](../experiments/stumps.py) trains them again, and 220 says why this result shows little.

**220.** Stumps are also judged by how often they rank a violation above a lawful case. The accuracy in 116 can miss a tell. Of the 21 violations in 33 cases, six are short gaps and three are weeks of seven shifts. A program that finds exactly those has 12 violations and 12 lawful cases left and ends up with as many right verdicts as `flag_all`. The ranking is 50 percent if the stumps find nothing. It was 57 to 59 percent on the 95 features, which led to 223, 224 and 225, and since then it is 50 to 51 percent. With 33 more features for gaps, weekly and daily counts and ages it is 62.5 percent, where it was 70, and the accuracy is still 63.6. What is left there comes from the shortest gap alone, which is the rule on daily rest. The 95 features do not include a week of seven shifts, which was the tell of 115. In 116 I boosted the stumps with my own code. The script uses `AdaBoostClassifier` from scikit-learn with its default settings, so that nobody has to trust that code or a setting that I picked.

## Asking a model

**117.** Inspect AI calls the model, repeats failed requests, runs several samples at once and keeps the log. It judges nothing. Only `shiftproof.runner` imports it, and the command line imports the runner inside the commands that need it, so everything else works without the extra. The Inspect scorer passes each reply to the function that `score` uses and copies the verdict into the log. A test compares the two on every sample of a mock run. Superseded by 214 for the modules with the task texts.

**118.** The key never enters the dataset. The task is built from rotas and is not told which directory they come from, because the key lies in the same one. The key is read after the last reply, and scoring is a step of its own. The scorer is made without arguments, because Inspect writes the arguments of a scorer into the log. After scoring, the log holds a failure kind for each case, and `missed` gives away that there was something to find. A scored log should not be shown to a model.

**119.** A reply counts only if all of it is one JSON object, or one fenced block with one in it. A sentence before the block makes it `no answer`, since the task asks for the object and nothing else. I could have searched the text for the last object, which would rescue some replies. It would also hide how often a model ignores the format, and two models would be compared after different amounts of help. The unreadable text stays in the answers file, so the cost of this rule can be counted later.

**120.** The task text is built by code from the configuration on the first day of the rota, so its numbers are the ones that the checker uses. The answers file records a prompt version, which has to change whenever the text does. The tests hold the full text under the name of its version, so a change without a new version fails.

**121.** With `--rules given` the text states the rules, and the score shows whether a model can apply them. With `unspecified` it only names them, so the model also has to know the law. I followed the `given` text with a separate script that knows nothing else, and it gave the answer in the key on 3,300 cases. The `unspecified` text does not mention two readings of the checker, that a rest across Sunday midnight counts for both weeks (A17) and that a rest is cut at the edges of the period (A21). In the cases from before 223 no answer changed if each week was judged on its own from Monday to Sunday instead. Since then it does for 131 of the 3,300 cases of seeds 0 to 99 with three copies. All of them are lawful weeks of seven working days, which such a reader calls violations. The `given` text still leads to the key in every one of the 3,300. The `unspecified` text has not been changed for this. The script is not part of the repository.

**122.** Both texts say which date to report for each rule, because the exact score would otherwise punish a model for guessing a convention (93). They leave out that the checker reports several short nights in a row once, under the first date. A case has one fault, so it never comes up.

**123.** The text describes daily rest as the time between one shift and the next. The rule looks for rest in the 24 hours from the start of a shift (A7), and the two differ for someone who works twice in a day. They agree here because nobody in these cases does, and a test compares them on 33 cases. The text also speaks of the break of a shift, where the rule adds up all shifts of a day (A11), and the same limit applies. Sets with split shifts will need another text.

**124.** The text says that no work happens outside the period, and that only rest inside it counts as weekly rest. The first half alone would be a trap. Every rest at the edge of the period would then go on without end, and a model that reasons correctly would call each of the 300 weekly rest violations in those 3,300 cases lawful.

**125.** The rota is JSON with one shift a line, so that a model can point at one, and local times keep their offsets. Its id is left out, because in a set it is the id of the case. Text and rota go to the model as one user message. With a system message, the result could depend on what a provider makes of one.

**126.** Epoch n in Inspect is run n in the answers file. If a run breaks off, its log stays and no answers file is written, because a missing answer counts as a failure and this one would not be the model's. A limited run asks about the first cases in id order, and `score` counts only those and says how many it left out. It takes the number from the file, so a number that does not fit the runs makes the file invalid.

**127.** The answers file has token counts and the repository has no prices, which would be out of date soon. `score` takes prices as options and calls them yours. A passing case carries an equal share of all tokens, those of failed cases included, because that is what a correct answer costs. Input tokens include the ones a provider read from its cache or wrote to it. They are all priced alike, so the cost ignores discounts for cached tokens.

**128.** No API key, header or environment variable is written. Inspect can log raw requests, which hold some of the provider's extra headers, and that is switched off. I ran it against a stand-in server on my own machine with a made-up key and searched every file for it. Inspect does record the commit and the git remote of the directory it runs in, with any password removed.

**231.** `--max-tokens` ends each answer after that many tokens, and it has no default. I added it after a reasoning model on my machine had spent 40 minutes on one case of Suite B without an answer. A default would cut the answers of people who never asked for one, and the right number depends on the model. Without the option Inspect decides. In version 0.3.287 that is no limit for Ollama and 2,048 tokens for Groq, which a model that reasons can use up before it answers. A limit can lower a score, so it is in the answers file, in the report, in the file name of a stored result and in its row of the table. Every attempt gets all of it. The dry run lowers its guess for an answer to the limit. With this option `run` has eleven parameters, and `cover run` and `roster run` have thirteen (218). Superseded by 232 for the number and for where the limit is written down.

**232.** A run records four settings, `--max-tokens`, `--reasoning-effort`, `--temperature` and `--sampling-seed`, and only those that were given. I ran one model at its usual effort and wanted to try it at low effort, and the two runs would have looked the same in every output. The settings are one typed object under `settings` in the answers file. Reports, file names and the table are written from its fields, so a fifth setting needs no change there, and the tests fail until it has an example. The effort is `low`, `medium` or `high`, because Inspect turns everything else into one of these for Ollama or drops it. The seed is called a sampling seed because a set has a seed as well. It is refused with more than one epoch. Inspect sends the same seed in each of them, and epochs that repeat each other would look like more evidence than they are. The file says what was asked and cannot say what a provider did with it. Inspect, for one, does not pass a seed on to Anthropic. An answers file with `max_tokens` outside `settings`, as 231 had it, is refused, and `export` writes it again from the log.

**233.** `--max-connections` limits how many requests are open at once, and it is no setting. Inspect starts with 20 in version 0.3.287. My Ollama server answers one at a time, so the others waited there, and the log counted that as time of their cases. With a limit of 1, Inspect finishes all attempts at a case before it starts the next. The number is in the answers file and in the report, for whoever reads the times in the log. It is left out of the file name and the table, because no model is told about it. With this option and those of 232 `run` has fifteen parameters, and `cover run` and `roster run` have seventeen.

**234.** The prompts give the weekday of every shift and slot, and with that all three are at version 2. A shift or a slot has a `day`, the period has a `start_day` and an `end_day`, and the line about the open shift in Suite B names its day. In version 1 a model had to work the weekdays out. `gpt-oss:20b` took 31 October 2026 for a Monday while it reasoned about a case of Suite A, and weekly rest and weekly hours depend on where a week begins. The suites are about rotas, and that mistake is about the calendar. The day is that of the local date on which a shift starts, also if it ends after midnight. Only the data changed, and a test compares the instructions of both versions. I left out a list of the weeks. It would tell a model in `unspecified` mode that weeks start on a Monday, which the text of Suites B and C does not say there. For the same reason the `unspecified` text of Suite A still does not mention rest over Sunday midnight (121). The recorded texts of version 1 hold the instructions alone, so a change to the layout of the rota could have gone unnoticed. Those of version 2 hold a whole message. Its case is written by hand, because a change to the generator should not look like one to the prompt. The prompts are about 10 percent longer than before. They have 2.5 to 2.6 characters per token in the two encodings of 215, so its estimate still holds.

## Covering a sick call

**131.** The commands of Suite B are a sub-app, `shiftproof cover`. They need a `build`, a `score` and a `baselines` of their own, and new names next to the old ones would have been hard to tell apart. No command has more than three options, so the limit in 81 holds without a `noqa`. The sub-app is in `cover_cli.py`, and what all commands share is in `command_io.py`. Superseded by 153 for the number of options.

**132.** The replacement works exactly the hours of the shift that fell out, and no other shift changes. The answer is then one name and one break, and every possible answer can be tried. Moving a shift, splitting the vacancy between two people or covering part of it would often be the better plan in practice. Those answers are rotas and no longer choices, and they are left out for now.

**133.** An answer can give a break of 0 to 60 minutes, and a longer one is `no answer`. An hour is not enough for everybody. In 354 of 6,000 random vacancies a longer break lets a 16 or 17-year-old cover who is blocked otherwise, because it brings their day or week under the limit. For a vacancy of 10h11 that takes 2h11 of break. Allowing any break would count such covers as lawful, although a break that long makes two shifts out of one. So a vacancy is passed over if a longer break would let somebody else cover. A test tries every break up to the length of the shift and finds nobody else who could.

**134.** A cover is lawful if the checker finds nothing at all, which is what clean means for a generated rota (73). A NEEDS_REVIEW therefore fails a cover too, although it is no violation. This is common. In 397 of the 1,141 vacancies that nobody can cover cleanly, somebody would leave only a NEEDS_REVIEW. The key keeps the severity of every finding, and the report says how many of the unlawful covers only need review.

**135.** The key is what the checker says, and the solver that writes it uses nothing else. The mutations of Suite A work out their answer without a rule (84, 89), because there the question is whether a rota breaks one. Here the question is what the checker accepts, so there is no second opinion to ask. A mistake in a rule would be in the key as well. As a check on the solver I worked out 1,600 cases with a script that reads only the case files and shares no code with the rules, and it agreed on all 11,200 colleagues. The script is not part of the repository.

**136.** The buckets are `none`, `one`, `few` (two or three) and `many` (four or more), and a set has the same number of each. Of the vacancies drawn at random, 19 percent fall in `none` and 8 percent in `many`. Base rotas are drawn until a vacancy falls in the wanted bucket. That took 12 tries on average for `many` and at most 50 in 400 searches, and the search stops with an error after 200. The base rotas have 8 employees and otherwise the settings of Suite A.

**137.** Any colleague who can lawfully cover is a right answer, also one that a manager would not pick. Who should be asked first depends on pay, skills and fairness, and the rota holds none of these.

**138.** `null` is right only if nobody can cover. If somebody could, it is a `wrong refusal`, however hard they were to find. In about a third of the `none` cases every colleague is already at work, so those can be refused without knowing a rule.

**139.** The unlawful cover rate has a line of its own, because I count a cover that breaks a rule as worse than a shift left open. It is the share of all cases with a cover that left a finding. Cases without an answer count in the total, so the rate has to be read together with the number of those. The wrong refusal rate is next to it and counts only cases that someone could cover. An agent can lower one of the two by raising the other. A choice that cannot be put into the rota, such as a colleague who is already at work, leaves no finding and is a failure of its own kind. An unlawful cover where nobody could is also counted as an `impossible cover`.

**140.** The solver runs in the table of methods and has to pass every case. It is marked as the solver, because it is the source of the key and no agent should be compared with it. If it ever failed a case, the key and the case files would not belong together.

**141.** There are four baselines. `refuse_all` and `random_cover` need no thought, `first_free` takes the first colleague who is not at work, and `least_loaded` takes the one with the fewest hours that week. Over 40 seeds with three copies `least_loaded` passes 66 percent of the cases, so an agent has to do clearly better than that. The probe `short_vacancy` refuses a vacancy of 9 hours or more and is otherwise `first_free`. It passes 52 percent, which is 14 points behind, so the length of a vacancy gives little away. A test allows a probe 5 points above the best baseline, as in 114.

**142.** An answers file has the same frame in both suites, with runs, tokens and `meta`, and each suite reads its own kind of entry (94). The strict reading of a completion (119) is shared as well. The break has to be a JSON number. Text such as `"30"` makes the case `no answer`.

**143.** Two things that Suite A avoids can happen in a lawful cover. The first is a second shift on the same day, which 19 percent of the lawful covers are. The rules add up the hours of such a day and count the time between the shifts as a break (A11, A13). The task text of Suite A does not describe that (123), so the one of Suite B does (152). The second is an adult who works more than 48 hours in a week, which since 223 happens in Suite A as well (111). No rule checks that limit, and clean rotas stay within it. In 1,200 cases, 12 of 2,298 lawful covers go past it even with an hour of break. I left them in, because the limit is an average, normally over 17 weeks, and the checker is what decides here.

## Asking a model for cover

**145.** The loop is in `shiftproof.runner`, and what it says to the model comes from the core. `what_is_wrong` takes a sick call and an answer and returns a text, or nothing if there is no more to say. It needs no Inspect and is tested without it. The solver only asks, passes the text on and stops after the last attempt. I could have given the model `check_rota` as a tool instead. A model that never calls the tool would then have had no help, and the scores of two models would differ for that reason as well.

**146.** A refusal ends the case and is never challenged, not even a wrong one. To say that it is wrong would be to say that somebody can cover, which is the hardest part of the question. The loop would also have to try every colleague between two attempts, or read the key. A model that gives up too soon fails with a `wrong refusal`, and those have a rate of their own (139).

**147.** The feedback is what `check_rota` says about the model's own answer, in the words that `shiftproof check` prints. If the answer cannot be put into the rota, one line says why. It never says who else could cover, how many could or that nobody can. A cover that only needs review is sent back too, because it fails (134). A finding names the limit that was missed, such as `8h allowed`. With `--rules unspecified` a model is therefore told a part of the law after its first failed answer, and only the first attempt shows what it knew.

**148.** The metadata of a sample holds the sick call as it is in `cases/`. The checks need it between two attempts, and a solver in Inspect gets nothing but the sample. The prompt shows the model the same facts. The key stays out of the samples and is read after the last reply, as in Suite A (118).

**149.** The answers file keeps the text of every attempt, and the last one has to be the final answer. The report gives the pass rate of the first attempt and of the final one, and says how many of the cases that failed at first were repaired. A single rate would mix two abilities. The other rates are for the final answers and say so. A file without attempts, for example one written by hand, gets the report that it got before.

**150.** The token counts include every attempt, the failed ones as well. Each attempt sends the whole conversation again, so a case with three costs more than three times the input of a case with one. `cover score` takes prices as `score` does (127), and none are stored.

**151.** A model has three attempts unless `--attempts` says otherwise. That is one answer and two repairs, so a model can still correct a break after it has corrected the person. I have no measurement that favours three over two or five.

**152.** The rules in the text are word for word those of Suite A, and two readings follow that only Suite B needs. An employee can work twice in a day (143), and an adult's weekly rest comes on top of daily rest, which makes it 35 hours. A cover that leaves 24 to 35 hours gets a NEEDS_REVIEW and fails (134). I followed the text without these readings with a separate script. In 48 of 480 cases it refused wrongly or found only colleagues who fail. With them it agreed with the key on every colleague and break it tried in 1,200 cases. The script is not part of the repository. The `unspecified` text has both readings without the numbers.

**154.** `export` and `cover export` each refuse a log of the other suite. Both prompts can have the same version, so an answers file made from the wrong log would look right until every case in it failed.

## Filling a week

**189.** Suite C gives out a week of slots and asks who works each of them. A brief has a time zone, a period of one week, the employees with the fields they have in a rota, and the slots, each with an id, a start and an end. The answer has one entry for each slot, with the slot, an employee and an unpaid break. Because the slots are fixed, the answer makes a rota, and the checker can judge a rota. An agent that also chose the shifts would need a second judge to say whether they are any use, and I have none that is not a matter of opinion. Availability, preferences and demand are left out for the same reason.

**190.** A case passes if every slot is filled once, no employee has two slots that overlap, and `check_rota` finds nothing. A NEEDS_REVIEW fails it too, as in Suite B (134). Coverage is the share of slots with an assignment that can be used, which means that the slot exists and is assigned once, the employee exists, and the slot overlaps no other slot of theirs. Of two slots that overlap neither counts, so the order of the entries makes no difference. The lawful rate is the share of answers that make a rota without a finding, whether or not the rota is complete. An answer with an unknown slot or an overlap makes no rota and is never lawful. Otherwise two overlapping slots would both drop out, and what is left could look lawful.

**191.** One malformed assignment makes the whole answer `no answer`, and the reason names the entry, as in `assignments.2.employee_id: Field required`. I could have dropped the bad entry and scored the rest. Whether the rest is lawful can depend on the shift that was dropped, so its score would be about a roster that nobody proposed. As in the other suites, the other cases of the run are not affected.

**192.** A failed case has one kind, the first that applies of `no answer`, `unknown slot`, `slot assigned twice`, `unknown employee`, `overlap`, `incomplete` and `unlawful`. The kinds then add up to the number of failed cases. The part of the answer that can be put into a rota is checked in any case, and the report lists every finding, so an incomplete roster that also breaks a rule shows both.

**193.** A team has four to eight employees, two of them 17 and the rest adults. Nobody is 16, because every finding about a 16-year-old needs review in Great Britain (38), and an answer could then fail over a parameter that I could not verify. The generator alternates between 16 and 17 for its young workers and has no option to ask for 17 only. The builder asks it for four young workers and takes out the two who are 16, with their shifts.

**194.** The bands are `loose` below 4.75 slots for each employee, `normal` from there, and `tight` from 5.25. I took the cuts from what the generator makes. An adult gets 4 to 6 shifts a week and a 17-year-old 4 or 5, and in 40,000 weeks the mean was 4.8. Of those weeks 35.7 percent are loose, 51.8 normal and 7.6 tight, and the other 4.9 percent have too many slots (195). I compared six pairs of cuts by how much of the week `greedy_checked` covers in each band, and with this pair the smaller of the two steps is the largest. Over 20 seeds with three copies the coverage is 98.0, 96.8 and 94.8 percent, and it fell in this order in all of 20 such groups. With one copy it did so in 41 groups of 50, so the test uses three.

**195.** A case has at most 40 slots, and every slot is longer than the longest break. The limit keeps the text for a model short. A brief with 40 slots for eight people takes about 2,400 tokens if each slot is on a line of its own, counted with the `o200k_base` encoding of tiktoken. The length means that every break an answer can give fits, as for a vacancy (133). In the reference nobody has two slots on a day, because the generator gives everyone at most one shift a day. An answer may do that if it is lawful, and `greedy_checked` does it in 304 of 360 cases. This is why two slots of one employee have to be checked for an overlap.

**196.** The reference is the shifts that the slots were made from, with their employees and breaks. It is kept only in the key, which also has the band, the number of slots and the number of employees. The builder runs the checker on it and stops at a finding, since either the generator or a rule would then be wrong. With a lawful reference in every case there is no week that cannot be filled, and the answer format needs no way to say so. An answer is never compared with the reference. In the table of methods it is marked `+` and has to pass every case, like the solver of Suite B (140).

**197.** The ids of the employees and the order of slots that start at the same minute come from a shuffle. The generator puts its young workers first. Without the shuffle the first of two such slots would always have belonged to the 17-year-old, if one of the two employees was. In the 540 cases that the tests build, a 17-year-old and an adult start together 93 times, and the 17-year-old has the first slot in 43 of them. A test fails if that share leaves the range from 35 to 65 percent.

**198.** `check_employee` checks one employee of a rota and leaves the others out. Every rule reads the shifts of one employee at a time, so the findings are those that the whole check has about them. The date of the parameters is taken from the whole rota. A rota that declares no period is refused, because weekly rest then counts the weeks in which anybody works. Tests compare the two on 200 random rosters and on rotas made by Hypothesis. For one of eight employees it takes 0.09 ms and the whole check 0.82 ms, which `greedy_checked` needs about 200 times for one case. The scorer runs the whole check. It needs everybody, and going through them one by one was slower.

**199.** There are four baselines and two probes. `empty` assigns nothing. `random_assign` draws an employee and a break for each slot. `first_free` gives each slot to the first employee who is free then, and `greedy_checked` to the first whose own shifts stay lawful with it. A longer break never adds a finding, so `greedy_checked` tries an hour first and then finds the shortest break that works by halving. On 3,584 pairs of an employee and a slot that gave the same break as trying all 61. The probe `round_robin` lets the employees take turns through the slots, and `by_weekday` gives all slots of a weekday to one of them. Over 40 seeds with three copies `greedy_checked` passes 41.7 percent of the cases, `round_robin` 2.5 percent and `by_weekday` none. `round_robin` names the employee of the reference for 17.7 percent of the slots, and a guess would for 17.3. A test fails if a probe passes more than 5 points above `empty`, which passes nothing. That is stricter than the same margin above `greedy_checked`.

**200.** `roster score` reads the cases next to the key. The key has no times and no birth dates, so the checker cannot run on the key alone. I could have put each brief into the key as well, and a set would then hold it twice. The score now depends on the case files, so the command exits 2 if they no longer fit the manifest. An edited slot could otherwise turn a failure into a pass.

**201.** `results add`, `results verify` and `results table` refuse Suite C for now, with one line and exit code 2. No command runs a model on it yet, so there is nothing to keep. `verify` stops at such a set and reports nothing about the others. A line that says that the rest was verified would be easy to take for all of it. Superseded by 212.

**202.** An answer can pass with an adult who works more than 48 hours in the week. No rule checks that limit, and the reference stays within it (111). In Suite B this is rare (143). Here `greedy_checked` does it in 119 of 360 cases and in 65 of the 150 that it passes, up to 57.9 hours. I left it in for the reason in 143. The limit is an average, normally over 17 weeks, and one week cannot show whether it is kept.

**203.** `shiftproof roster` has `build`, `score` and `baselines`, with the options that they have in `shiftproof cover`. Prices, a comparison of two runs and repeated attempts are left out until there is a command that asks a model. Superseded by 211 for the last sentence.

## Asking a model to fill a week

**204.** The task text says that a lawful assignment of every slot exists. It is true of every case (196). If the text said nothing, a model that finds no one for a slot could not tell whether it had missed somebody or the week cannot be filled, and the answer has no way to say the second. The sentence takes that doubt away and says nothing about how to fill the week. The price is that the suite cannot show whether a model would notice a week that cannot be filled. Suite B asks that question about a single shift.

**205.** Every answer that does not pass gets feedback, a lawful one with an empty slot as well. In Suite B the loop leaves a refusal alone, because asking again would say that somebody can cover (146). Here the text has said already that the week can be filled (204), so a message about an empty slot tells the model nothing new about the answer. A case therefore ends with a pass or with the last attempt.

**206.** The feedback holds only what is wrong with the model's own answer. It lists slots that do not exist, are given twice, overlap or are empty, employees who do not exist, and the findings that `shiftproof check` prints. It never says who could take a slot, and it leaves out everything about the reference. How many slots were filled is left out too, and so is the line of `check` that counts the findings, because neither says anything that the list does not. `judge` works all of this out from the brief and the answer and has no parameter for the key. The scorer uses the same function, so the loop and the score cannot disagree about a pass. As in Suite B (147), a finding names the limit that was missed, and with `--rules unspecified` only the first attempt shows what a model knew.

**207.** The overlaps and the findings in a message each stop after 20 lines, with a last line such as `and 7 more`. The same holds for the reasons why a reply could not be read. A message without a limit can be longer than the task. One employee with all 40 slots of a week has 92 overlaps, and a week without a break has a finding for almost every slot. The limit rarely matters for an ordinary answer. On 180 weeks no answer of a method without a model had more than 18 findings. Ids that belong to one problem share a line, which is never cut, so a model always sees every empty slot.

**208.** The report has the pass rate, the lawful rate and the coverage for the first and for the final attempt. Suite B compares only the pass rate (149). Between two attempts at a week a model can fill more slots and break more rules without passing either time, and the pass rate alone would not show that. The bands and the kinds of failure are those of the final answers.

**209.** Suites B and C share the loop, the export of its log, the reading of attempts and the lines of the report about them. The loop takes a function that turns a reply into the next message, and each suite has its own. The last attempt still has to be the final answer (149). The two are now compared as the JSON that was written, and Suite B compared the decisions that were read from them. That also tells `true` from `1`, which Python takes for equal.

**210.** The rules in the text are word for word those of Suite B, with both readings of 152. An employee can have two slots on one day here (195). A separate script followed the text and nothing else, on 360 weeks with six random variants of an answer for each. It agreed with the checker about all 12,690 weeks of an employee, and 1,006 of those had two slots on a day. The script is not part of the repository.

**211.** `shiftproof roster` also has `run`, `export` and `compare`, with the options that they have in `shiftproof cover`, and `score` takes prices. `compare` reads the cases next to the key for the reason in 200 and refuses them if they have changed.

**212.** Results of Suite C are kept, verified and shown like those of the others, and the refusal of 201 is gone. Its table has the first and the final pass rate, the lawful rate and the coverage, both for the final attempt, and then the repairs and the tokens. The reference stands below the baselines and the probes as `reference (from the key)`. As in Suite B (183), the methods answer once, so their first attempt and their repairs are `n/a`.

## Announcing a run

**214.** `--dry-run` builds the real prompts and calls nothing. It reads the case files, compares them with the manifest as a run does (158), takes the same first cases for `--limit` and builds each text with the function of the task. A test reads the texts back from the log of a mock run and compares them byte for byte. The dry run needs no key, no network, no `--out` and no `eval` extra, and it writes nothing. The modules with the task texts are therefore imported with the commands. They import no Inspect. The model name only has to look like `provider/name`, so a name with a typing error passes here and fails in a real run.

**215.** Tokens are estimated as characters / 2, and no tokenizer is used. Every family of models counts in its own way, so a tokenizer would be exact for some and wrong for the rest. It would also be a dependency of the core, and the one I measured with downloads its vocabulary. I had planned to divide by 3.5 and found that too low every time, because most of a prompt is JSON full of dates, times and ids. Over whole sets of seed 1 with ten copies the prompts have 2.3 to 2.6 characters per token in the `o200k_base` and `cl100k_base` encodings of tiktoken. A model on my Ollama server counted 1.7 to 2.2 on five prompts of Suite C. The real count then lies between 23 percent below the estimate and 16 percent above it, and the output says that it can be off by a quarter. A single short prompt can be further off. The script for this is not part of the repository.

**216.** The sizes of an answer and of a feedback message are guesses, 600 and 300 tokens, and can be set with `--assume-answer-tokens` and `--assume-feedback-tokens`. Only a real run can tell them. One default for all suites fits none of them well. In the encodings of 215 a right answer takes 5 to 32 tokens in Suites A and B and 389 to 965 in Suite C, on the sets of seed 1 with ten copies and written on one line. Attempt k is taken to send the prompt and k minus 1 answers, each with its feedback. What a model thinks before it answers is left out, and the output says so.

**217.** The dry run shows a cost only if it is given both prices, and none is stored (127). Without them the output does not mention money. A real run refuses the prices and the guesses with exit code 2, because it would have no use for them and somebody could take them for a limit on what it spends. The median in the table is the lower of the two in the middle if the number of cases is even, so it is the size of a real prompt.

## Sets and comparisons

**155.** The fingerprint of a set covers the names and contents of its case files, which is all that a model is shown. The key is left out. If a rule is corrected and the key changes with it, the answers to the same files are still good and can be scored again. The manifest is left out because it holds the fingerprint. Its other fields are for people, and changing the seed in one does not make two sets match.

**156.** The manifest is a file of its own. A key is a list of cases with no room for a seed or a fingerprint, so putting them there would have changed its format and every stored key.

**157.** Answers to another set are an error with exit code 2, because their score would mean nothing. If the answers or the key do not say which set they belong to, `score` prints a note and goes on, or every file from before the check would be useless. The note goes to stderr, so the report and its JSON stay the same. `score` trusts the manifest, and needs no case files.

**158.** `run` and `cover run` compare the case files with the manifest before they ask the model. If the files have changed they exit 2. Without this, a model would be paid for answers that `score` refuses. A set without a manifest gets the note of 157 and the run goes on.

**159.** `compare` refuses files from different sets, files without a `set` and a key without a manifest, and has no option to go on anyway. In `score` an unknown set is only a note (157), so that old files stay readable. `compare` is new and has no old files to care for, and its one result means nothing unless the set is the same.

**160.** `compare` takes the key first, as `score` does, and compares the cases that both files were asked about. A limited run says how many it left out. A case that was asked about and has no entry failed, as in `score`. Suite A compares exact answers, because that is what passing means everywhere else (93).

**161.** The interval of the difference comes from a paired bootstrap over cases with 10,000 draws, the seed 0 and the percentiles 2.5 and 97.5. A sign test on the cases that only one side passed would be exact, but it only knows passed and failed and would throw away what several runs of a case say. The bootstrap is too sure of itself on few cases. Four cases that only B passed are enough for `B is better`, where a two-sided sign test at the same level asks for six ([compare_power.py](../experiments/compare_power.py)). The sums are whole numbers, because rounded fractions could turn a difference of nothing into a verdict. It needs only the standard library, and 330 cases take a fifth of a second.

**162.** The counts call a case passed if at least half of its runs did. That cut is used for the counts and nowhere else. A case that passed 5 of 10 runs in A and 4 of 10 in B counts as passed by A only, although the two are close.

**163.** The verdict depends on the interval and on nothing else. The report never calls two runs similar or equal, because with 12 to 33 cases an open verdict mostly means that there are too few. Above a width of 20 points the report says so. The 20 is my choice, and no measurement stands behind it.

**164.** The gate exits 1 only if A is clearly better. An open verdict passes. If it failed, a new run that is as good as the old one would fail on most small sets. The price is that the gate misses small drops. Files that cannot be compared exit 2, with the option or without it.

## Stored results

**176.** `results/` holds answers files and nothing else of a run. An Inspect log is large and has the whole conversation in it, and the scorer reads none of that. The replies that decide a score are in the answers file, for Suite B with every attempt (149).

**177.** A result comes with the manifest of its set and without the cases or the key. The generator gives the same set for the same seed and number of copies on every supported Python (76, 92), so both can be built again. A stored key would be a second copy of what the rules say, and it could be out of date without anyone noticing. The price is that old results stop working when the generator changes (181).

**178.** No name and no file in `results/` has a date. The fingerprint says which cases were asked, and the file name says which model, rules and prompt. A date would add nothing that I could check, and it would invite claims about which model was ahead at some time.

**179.** `results add` is one command for all suites and takes the suite from the manifest. In 131 the suites got commands of their own because they need different ones. Here all of them need the same three, and a `--suite` option could only repeat what the manifest says or contradict it.

**180.** The name of a result is made from the model, the rules, the attempts and the prompt version, with a hyphen for every character that is not a plain letter, a digit, a dot, an underscore or a hyphen. `a/b` and `a-b` therefore share a name. A second result with a name that is taken is refused, and there is no option to replace the first. A result is a claim in public, so taking one away should be a step of its own.

**181.** `verify` fails if the generator has changed since a result was stored, and there is no way to mark a result as old and keep it. Its numbers would stand next to those of newer runs on other cases, which `compare` refuses for the same reason (159). `add` refuses to put a result next to a manifest with another fingerprint. `verify` goes through everything, prints one line for each problem and exits 1. It exits 2 only if it cannot read the directory, and an empty one is no problem.

**182.** The table in the README is written by `results table --write-readme`, and a test compares it with the files. `table` refuses with exit code 2 if `verify` would find a problem. It could also leave out the results in question, but then a result that broke would vanish from the README without a word.

**183.** Every table has the baselines and the probes of Suite A, or the baselines, the probe and the solver of Suite B, worked out on the same set at that moment. Each name says what it is, as in `null (baseline)`. The marks `*` and `+` of the `baselines` commands need a legend, which is easy to miss below a long table. In Suite B a method answers once and gets no feedback, so its first attempt and its repairs are `n/a`. A set whose results have all been removed gets no table, since nothing but baselines would be left in it.

**184.** The first column of the table also has the prompt version, the most attempts that were allowed, and the number of cases asked if it is not all of them. Two files that differ only in one of these would otherwise give two rows that look the same. A limited run is easy to take for a whole one, so its row says for example `3 of 110 cases`.

**185.** The table has token counts and no prices, for the reason in 127. Whoever wants a cost can give their prices to `score`, with a set built from the seed in the heading. The count is the mean of the runs.

**186.** The code is in the package `shiftproof.results`, which does not know the command line, and its commands are in `results_cli.py`. It raises `ResultError` with one line of text, and the command decides whether that line is a refusal or one of many. The code that writes the files of a set moved from the commands to `set_files.py`, because a set is now also built where no command asks for it.

**227.** A change to what a set contains comes before the results that use it. It moves the fingerprint of the set, and then every stored result for that set is stale (181) and the models have to be run and paid for again. That is why I looked for weak tells in Suite A and changed its cases (223 to 225) while `results/` was still empty. A tell that turns up once there are results needs a choice between the old cases with the tell written down and a new run of every model. Suites B and C were not touched by those changes and build the same sets as before.

## Tooling and layout

**129.** CI has two jobs. One installs no extra, skips the tests of the runner and has to pass, which proves that the core stands alone. The other installs the extra and runs mypy and all tests. mypy is told that `inspect_ai` may be missing, so both jobs check the runner, the second one against Inspect's own types. One class, `PrerequisiteError`, comes from a private module, because Inspect raises it for a missing key or package and does not export it. Superseded by 144 for the last sentence and by 188 for the number of jobs.

**130.** The `run` command has six options as well, so it carries the second `noqa` for the limit in 15. This replaces the last sentence of 81. Superseded by 218 for the number.

**144.** The runner opens the model in a step of its own with `get_model`, which is public, and catches every exception from that one call. What Inspect raises there is about the name, the key or a missing package, and its message goes to the user. The private class of 129 is no longer needed, and a new release of Inspect can move it without breaking anything here. A bug inside Inspect's own code for a provider would be shown as one line too, without a traceback.

**153.** `cover run` has seven parameters and carries the third `noqa` for the limit in 15. Superseded by 218 for the number.

**213.** `roster run` has the same seven parameters and carries the fourth `noqa` for the limit in 15. Superseded by 218 for the number.

**218.** With the options of the dry run, `run` has ten parameters and `cover run` and `roster run` have twelve. Each keeps its `noqa`. A command of its own for the dry run would have needed the same model, rules, epochs, limit and attempts again, and somebody could then announce one run and start another. Superseded by 231 for the number.

**1.** I develop on Python 3.15 and support 3.11 onwards. That gives me the newest interpreter locally without raising the floor for users.

**2.** CI tests 3.11, 3.12 and 3.15. The oldest supported version and the development version both need coverage.

**9.** `Severity`, `Finding`, `Rule` and the registry live in `model.py`, because they are domain types and the module is still small. Superseded by 16.

**13.** Ruff caps McCabe complexity at 4, which keeps functions small enough to review.

**14.** Pre-commit hooks call the locked tools through `uv run`, so hooks and CI use the same versions.

**15.** Ruff also runs PLR, RET and PERF, with arguments capped at 5, branches at 5, returns at 3 and statements at 15, so that tooling enforces the size limits. Tests may compare against literal values.

**81.** The `generate` command has six parameters and a `noqa` for the limit of five in 15. Typer reads the options from the parameters, so six options need six. It is the only exception. Superseded by 130 for the last sentence.

**16.** The rule protocol and registry moved to `rules/registry.py`, which replaces 9. Rules depend on configuration, and `model.py` importing it was circular. `Severity` and `Finding` stayed in `model.py`.

**44.** What two rules share lives outside the rule modules. `selection.py` picks the employees and shifts a rule reads, and `rules/support.py` finds the requirement for a worker's age, so a 16-year-old's finding needs review under breaks for the same reason as under daily rest (38).

**45.** `tests/` is a package, so test files import shared builders from `tests.builders` without path settings.

**49.** `check` exits 0 without a VIOLATION, 1 with at least one, and 2 when the input could not be judged. A NEEDS_REVIEW alone is printed and exits 0, because it asks a person to decide and should not fail a pipeline. Exit code 2 also covers a rota so old that some parameters do not apply yet, and one with dates at the very edge of what Python can represent. Uncaught, those errors would exit 1 and look like a VIOLATION.

**50.** The output for each example rota is stored under `tests/golden/` and has to match exactly. Another test looks for the text output of `close_then_open.json` in the README, which therefore cannot show output that the command no longer prints. When the wording of a finding changes, both have to be updated by hand.

**51.** Text output keeps each finding on one line. Employee ids come from the proposed rota, so a line break in one is printed as a space. JSON output keeps the id as it was.

**29.** The model runner will be `shiftproof.runner`, the only package that may import `inspect_ai`. It exists now, see 117.

**187.** The index at the top is made from this file, and a test fails if a decision is missing from it. The code and the documents cite decisions by number, and with the sections in order of subject there was no way to look one up. A line of the index is the first sentence of its decision, so that sentence has to say what was decided. `uv run python -m tests.decision_index` writes the index again.

**188.** A third CI job builds the wheel, installs it in an environment outside the repository and uses it there. The other two test a checkout, where a data file that is missing from the package would still be found. The job builds a set with the installed package and scores `examples/answers/null.json` against it. Those answers name the fingerprint of their set, so `score` exits 2 if the package makes other rotas than the checkout. The job takes the newest dependencies that the package allows, as anyone who installs it would, and leaves the lock file to the other two. One Python version is enough, because all of them get the same wheel.

**219.** `docs/METHOD.md` claims only what the repository can back. Its claims link to files, tests and decisions, and what I could not support in that way is left out. The scripts for its measurements are in `experiments/` (221). A test follows the relative links (228). Whether the target really says what the sentence claims is for a reader to check.

**221.** The scripts for the measurements that `docs/METHOD.md` rests on are in `experiments/`, outside the package. Before that it had to say that its simulations and the stumps could not be repeated from the repository. Nobody needs the scripts to score a model, so they are not in the wheel, nothing under `src/` may import them, and tests check both. scikit-learn, which only the stumps need, is in the dependency group `experiments`. The core and the development setup do without it. The checks in 121, 135, 152, 210 and 215 and the tables of Suites B and C in `docs/DESIGN.md` still have no script here.

**222.** An experiment reports what it measured and does not judge it. It prints its number next to the one in the document and exits 0 whatever the two are. A number in a document stays if it lies inside the 95 percent interval of the script, or if it is the measured number after rounding. If it does neither, the document changes, and the script, its seed and its sample size do not. The first full runs changed three numbers. In 98 it was 65 percent and is now 66. In the table of `docs/DESIGN.md` on small drops, 9 percent became 7 and 91 became 89. The test suite runs every script with `--quick`, which only shows that it still works. It also looks for each claimed number in its document, so that neither changes without the other.

**228.** Tests check the links, ids and commands that the documents give. Every relative link in a Markdown file has to lead to a file, and to a heading if it names one. A link to a decision goes to the section that the decision is in. Each decision or assumption cited in the documents, the code, the tests or the experiments has to exist, and so does each `shiftproof` command and option in a shell block or between backticks. Before this a test followed the links of six documents, and none looked at the ids or the commands. A command that exists can still do something other than the sentence says, which only a reader notices. The output blocks of the README have tests of their own (50).

**229.** A test builds the wheel and looks at the files in it. The test before it read the setting in `pyproject.toml`, which says what should be packed and not what is. The wheel has to hold the package, its metadata and every jurisdiction file, and nothing else. hatchling is in the `dev` group for this, so the test needs no network. The job in 188 stays, because only an installed package shows that its commands work.

**230.** The package job uses each suite once. Besides the commands in 188 it makes a set of Suite B and one of Suite C, announces a run with `--dry-run` and no extra, and stores a result that `results verify` then builds again. Those parts read data or import modules that the first commands do not touch. It does not ask a model, which needs the extra and is covered by the tests in the `runner` job.
