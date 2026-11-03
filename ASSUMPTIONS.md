# Assumptions

| ID | Jurisdiction | Assumption | Reason | Affected rules |
| --- | --- | --- | --- | --- |
| A1 | All | Employees under the minimum working age are out of scope. | Child employment has its own law, which is not modelled. | All |
| A2 | All | Age bands are applied on the business date. | A shift that runs past midnight is judged at one age. | All that depend on age |
| A3 | GB | GB means Great Britain, not Northern Ireland. | The Working Time Regulations 1998 extend to Great Britain only. | All |
| A4 | GB | A minimum working age of 16 stands in for the end of compulsory school age. A 16-year-old may not have reached it yet, so a finding that depends on it is NEEDS_REVIEW. A 15-year-old who has passed school-leaving age may be a young worker in law and is treated here as out of scope. | The real date depends on birth date and nation. | All that depend on age |
| A5 | All | A 29 February birthday falls on 1 March in other years. | One consistent choice, not checked against statute. | All that depend on age |
| A6 | All | Daily rest is judged over the 24 hours from each shift start. | Regulation 10 of the Working Time Regulations 1998, as made, asks for rest in each 24 hour period during which someone works, and does not say when a period starts. | daily_rest |
| A7 | All | One long enough rest anywhere in those 24 hours is enough, even after a short night. An adult who works 20:00 to 23:00 and then 05:00 to 09:00 passes, because 09:00 to 20:00 is free. | This follows the wording of regulation 10. GOV.UK and Acas describe 11 hours between working days, which would not allow it. | daily_rest |
| A8 | All | A shift is busy for its whole span, including any unpaid break. | A rota gives the length of a break, not when it falls. | daily_rest |
| A9 | All | Rest before an employee's first shift in the rota is unknown and not judged. Time after their last shift counts as free. | The rota is the only record of work. | daily_rest |
| A10 | All | Derogations and compensatory rest are not modelled, so a finding can describe a lawful rota. | They depend on facts a rota does not hold. Regulations 10(3) and 22, as made, relax daily rest for work split up over the day, and 22 also covers some changes of shift. | daily_rest |
