# Assumptions

shiftproof takes the following as given. The code refers to entries by id, so the ids do not change.

## A1. Child employment

Employees under the minimum working age are out of scope, and their shifts produce no findings. Child employment has its own law, which is not modelled.

Jurisdiction: all. Affects: every rule.

## A2. Age is taken on the business date

The business date is the local date on which a shift starts. A shift that runs past midnight is judged at one age, even if the worker has a birthday during it.

Jurisdiction: all. Affects: every rule that depends on age.

## A3. GB means Great Britain

Northern Ireland is not included. The Working Time Regulations 1998 extend to Great Britain only.

Jurisdiction: GB. Affects: every rule.

## A4. The minimum working age is 16

This is an approximation, in which 16 stands in for the end of compulsory school age. The real date depends on birth date and nation. A 16-year-old may not have reached it yet, so their findings are marked NEEDS_REVIEW. A 15-year-old who has passed school-leaving age may be a young worker in law and is treated here as out of scope.

Jurisdiction: GB. Affects: every rule that depends on age.

## A5. Birthdays on 29 February

Someone born on 29 February has their birthday on 1 March in other years. It is one consistent choice, and it has not been checked against statute.

Jurisdiction: all. Affects: every rule that depends on age.

## A6. Daily rest starts counting when a shift starts

The rule judges the 24 hours from each shift start. Regulation 10 of the Working Time Regulations 1998, as made, asks for rest in each 24 hour period during which someone works, and does not say when a period starts.

Jurisdiction: all. Affects: daily_rest.

## A7. A short night can pass

One long enough rest anywhere in the 24 hours from a shift start is enough, even after a short night. An adult who works 20:00 to 23:00 and then 05:00 to 09:00 passes, because 09:00 to 20:00 is free. This follows the wording of regulation 10. GOV.UK and Acas describe 11 hours between working days, which would not allow it.

Jurisdiction: all. Affects: daily_rest.

## A8. An unpaid break is not rest

A shift is busy for its whole span, including any unpaid break. A rota gives the length of a break and does not say when it falls, so no part of a shift can be counted as rest.

Jurisdiction: all. Affects: daily_rest.

## A9. Work outside the rota is unknown

The rota is the only record of work. Rest before an employee's first shift in it is therefore unknown and not judged, and time after their last shift counts as free. Regulation 12(5) adds up a young worker's hours across employers, and hours worked for anyone else are unknown here too.

Jurisdiction: all. Affects: daily_rest, breaks.

## A10. A finding can describe a lawful rota

Derogations and compensatory rest are not modelled, because they depend on facts a rota does not hold. Regulations 10(3) and 22, as made, relax daily rest for work split up over the day, and 22 also covers some changes of shift. Regulation 12(3) lets a collective or workforce agreement change an adult's break.

Jurisdiction: all. Affects: daily_rest, breaks.

## A11. Working time is added up per business date

Regulation 12 speaks of daily working time, so the breaks rule adds up every shift that starts on one business date. Each shift counts as its length minus its unpaid break, in real elapsed time. A shift from 22:00 on 28 March 2026 to 05:00 the next morning is 6 hours, because the clocks went forward, and an adult needs no break for it.

Jurisdiction: all. Affects: breaks.

## A12. A night shift belongs to one day

A shift that runs past midnight counts wholly toward the day it starts. Regulation 2(1), as made, defines a day as 24 hours beginning at midnight, and read literally that would split the shift in two. An adult who works 22:00 to 05:00 without a break gets a VIOLATION here for 7 hours, while the literal reading gives 2 hours and then 5, and asks for no break. GOV.UK and Acas describe a break during the working day and do not mention midnight.

Jurisdiction: all. Affects: breaks.

## A13. Only the longest single break counts

A break is the unpaid break of one shift, or the time off between two shifts that start on the same business date. Breaks do not add up, because regulation 12(3) asks for an uninterrupted period for an adult. For a young worker 12(4) says "consecutive if possible", which a rota cannot show, so breaks that are long enough only when added together are marked NEEDS_REVIEW. Time off that runs into the next business date is rest and is left to daily rest.

Jurisdiction: all. Affects: breaks.

## A14. Paid breaks are invisible

The rota has no field for a paid break, so a shift whose only break is paid is reported as having none. Unpaid minutes are one number, which the rule takes as a single break even if they were taken in parts. When they fall is unknown as well (A8). GOV.UK and Acas say a break should not come at the start or end of the day, and the rule cannot check that.

Jurisdiction: all. Affects: breaks.

## A15. One date decides the parameters

A rota is judged under the parameters in force on its first business date, unless the caller gives another date. If the law changed on 1 April, a rota that runs from 30 March to 5 April would be judged under the old figures for all seven days. Only the parameters are fixed this way. Age is still taken on the date of each shift (A2).

Jurisdiction: all. Affects: every rule.
