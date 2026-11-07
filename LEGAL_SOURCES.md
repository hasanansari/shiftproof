# Legal sources

Each row is one entry in the Great Britain configuration and links to the page that entry cites. An UNVERIFIED entry has no access date, and a finding that relies on it is marked NEEDS_REVIEW.

| Entry | Jurisdiction | Effective from | Status | Source | Accessed |
| --- | --- | --- | --- | --- | --- |
| young_worker_under_age | GB | 1998-10-01 | IN_FORCE | [Working Time Regulations 1998, reg. 2(1)][as-made] | 2026-11-02 |
| minimum_working_age | GB | 1998-10-01 | UNVERIFIED | [Working Time Regulations 1998, reg. 2(1); GOV.UK School leaving age][leaving-age] | not set |
| daily_rest | GB | 1998-10-01 | IN_FORCE | [Working Time Regulations 1998, reg. 10][rest-guide] | 2026-11-02 |
| breaks | GB | 1998-10-01 | IN_FORCE | [Working Time Regulations 1998, reg. 12][rest-guide] | 2026-11-02 |
| weekly_rest | GB | 1998-10-01 | IN_FORCE | [Working Time Regulations 1998, reg. 11][as-made] | 2026-11-02 |
| young_worker_hours | GB | 2003-04-06 | IN_FORCE | [Working Time Regulations 1998, reg. 5A][reg-5a] | 2026-11-07 |

## How these were checked

legislation.gov.uk refused automated requests on 2026-11-02, so the entries with that access date were checked elsewhere. A [copy of SI 1998/1833 as made][as-made], on a local authority website, gave the 1 October 1998 start, the Great Britain extent and the text of regulations 2, 10, 11, 12 and 22.

The [GOV.UK guide][rest-guide] agrees with it on daily rest, breaks, young worker rest and the two adult weekly rest options it lists. It leaves out the third, two 24 hour periods per fortnight, which [Acas guidance][acas] also gives.

Regulation 5A is not in that copy, because it was added later. Automated requests for it got an empty page on 2026-11-07, so I opened three legislation.gov.uk pages in a browser that day, and `young_worker_hours` was checked against screenshots of them. [Regulation 5A][reg-5a] states the limits of eight hours a day and 40 a week, and a note under it says that SI 2002/3128 inserted it on 6 April 2003. [Regulation 6 of that instrument][si-2002-3128] has the same text. The third page was [regulation 27A][reg-27a], which lists exceptions. No other page on the site was opened, so regulation 27 has been read only as made. [GOV.UK][weekly-hours] gives the same two limits.

`minimum_working_age` is UNVERIFIED because 16 only approximates a school-leaving date (A4 in [ASSUMPTIONS.md](ASSUMPTIONS.md)).

[as-made]: https://www.sheffield.gov.uk/sites/default/files/2024-03/the_working_time_regulations_1998.pdf
[leaving-age]: https://www.gov.uk/know-when-you-can-leave-school
[rest-guide]: https://www.gov.uk/rest-breaks-work/print
[weekly-hours]: https://www.gov.uk/maximum-weekly-working-hours
[reg-5a]: https://www.legislation.gov.uk/uksi/1998/1833/regulation/5A
[reg-27a]: https://www.legislation.gov.uk/uksi/1998/1833/regulation/27A
[si-2002-3128]: https://www.legislation.gov.uk/uksi/2002/3128/regulation/6/made/data.htm
[acas]: https://www.acas.org.uk/rest-breaks
