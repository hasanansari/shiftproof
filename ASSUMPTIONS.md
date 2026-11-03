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

The rota is the only record of work. Rest before an employee's first shift in it is therefore unknown and not judged, and time after their last shift counts as free.

Jurisdiction: all. Affects: daily_rest.

## A10. A finding can describe a lawful rota

Derogations and compensatory rest are not modelled, because they depend on facts a rota does not hold. Regulations 10(3) and 22, as made, relax daily rest for work split up over the day, and 22 also covers some changes of shift.

Jurisdiction: all. Affects: daily_rest.
