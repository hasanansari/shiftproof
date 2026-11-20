# Assumptions

shiftproof takes the following as given. The code refers to entries by id, so the ids do not change.

## A1. Child employment

Employees under the minimum working age are out of scope, and their shifts produce no findings. Child employment has its own law, which is not modelled.

Jurisdiction: all. Affects: every rule.

## A2. Age is taken on the business date

The business date is the local date on which a shift starts. A shift that runs past midnight is judged at one age, even if the worker has a birthday during it.

Jurisdiction: all. Affects: every rule that depends on age.

## A3. GB means Great Britain

Northern Ireland is not included. The Working Time Regulations 1998 extend to Great Britain only. A rota can list an employee under NI, but no configuration exists for it, so the check stops with an error that says so.

Jurisdiction: GB. Affects: every rule.

## A4. The minimum working age is 16

This is an approximation, in which 16 stands in for the end of compulsory school age. The real date depends on birth date and nation. A 16-year-old may not have reached it yet, so their findings are marked NEEDS_REVIEW. A 15-year-old who has passed school-leaving age may be a young worker in law and is treated here as out of scope.

Jurisdiction: GB. Affects: every rule that depends on age.

## A5. Birthdays on 29 February

Someone born on 29 February has their birthday on 1 March in other years. It is one consistent choice, and it has not been checked against statute.

Jurisdiction: all. Affects: every rule that depends on age.

## A6. Daily rest starts counting when a shift starts

The rule judges the 24 hours from each shift start. Regulation 10 of the Working Time Regulations 1998, as made, asks for rest in each 24 hour period during which someone works, and does not say when a period starts. The Irish Acts have the same gap.

Jurisdiction: all. Affects: daily_rest.

## A7. A short night can pass

One long enough rest anywhere in the 24 hours from a shift start is enough, even after a short night. An adult who works 20:00 to 23:00 and then 05:00 to 09:00 passes, because 09:00 to 20:00 is free. This follows the wording of regulation 10. GOV.UK and Acas describe 11 hours between working days, which would not allow it.

Jurisdiction: all. Affects: daily_rest.

## A8. An unpaid break is not rest

A shift is busy for its whole span, including any unpaid break. A rota gives the length of a break and does not say when it falls, so no part of a shift can be counted as rest.

Jurisdiction: all. Affects: daily_rest, weekly_rest.

## A9. Work outside the rota is unknown

The rota is the only record of work. Rest before an employee's first shift in it is therefore unknown and not judged, and time after their last shift counts as free. Regulations 5A(2) and 12(5) add up a young worker's hours across employers, and hours worked for anyone else are unknown here too. Ireland has the same duty in section 33 of its 1997 Act and section 10 of its 1996 Act. Weekly rest marks a week for review when it depends on time outside the rota (A20). A rota can settle part of this by declaring a period (A21).

Jurisdiction: all. Affects: daily_rest, breaks, weekly_rest, young_hours.

## A10. A finding can describe a lawful rota

Derogations and compensatory rest are not modelled, because they depend on facts a rota does not hold. Regulations 10(3) and 22, as made, relax daily rest for work split up over the day, and 22 also covers some changes of shift. Regulation 12(3) lets a collective or workforce agreement change an adult's break.

Weekly rest has more of these than daily rest and breaks. Regulation 11(8) lets a young worker's 48 hours be interrupted when work is split up over the day, or cut to 36 hours for technical or organisational reasons. For adults, regulations 18, 20, 21 and 22, as made, set 11(1) and (2) aside for some sectors, kinds of work and changes of shift, and 23 lets a collective or workforce agreement change or exclude them.

A young worker's hours have an exception in regulation 27A. The cap does not apply to work that is needed to keep a service or production going or to meet a surge in demand, if no adult is available and the work does not harm the young worker's education or training. Regulation 27, as made, relaxes their daily rest and breaks for urgent temporary work that follows an exceptional event and that no adult is available to do. Its current text was not opened, so whether it now covers hours as well is unverified.

Ireland has exceptions of its own (A24).

Jurisdiction: GB. Affects: daily_rest, breaks, weekly_rest, young_hours.

## A11. Working time is added up per business date

Regulation 12 speaks of daily working time, so the breaks rule adds up every shift that starts on one business date. Each shift counts as its length minus its unpaid break, in real elapsed time. A shift from 22:00 on 28 March 2026 to 05:00 the next morning is 6 hours, because the clocks went forward, and an adult in Great Britain needs no break for it. A young worker's hours are added up in the same way (A22). In Ireland a stretch of work within the day can count as well (A27).

Jurisdiction: all. Affects: breaks, young_hours.

## A12. A night shift belongs to one day

A shift that runs past midnight counts wholly toward the day it starts. Regulation 2(1), as made, defines a day as 24 hours beginning at midnight, and read literally that would split the shift in two. The Irish Act for young workers defines a day in the same way. An adult who works 22:00 to 05:00 without a break gets a VIOLATION here for 7 hours, while the literal reading gives 2 hours and then 5, and asks for no break. GOV.UK and Acas describe a break during the working day and do not mention midnight.

For a young worker's hours the same choice can hide a long day. A 17-year-old who works from Monday 22:00 to Tuesday 06:00, and again on Tuesday from 16:00 to midnight, has 8 hours on each date and passes. Counted from midnight to midnight, Tuesday has 14.

Jurisdiction: all. Affects: breaks, young_hours.

## A13. Only the longest single break counts

A break is the unpaid break of one shift, or the time off between two shifts that start on the same business date. Breaks do not add up, because regulation 12(3) asks for an uninterrupted period for an adult. For a young worker 12(4) says "consecutive if possible", which a rota cannot show, so breaks that are long enough only when added together are marked NEEDS_REVIEW. In Ireland it is the other way round (A26). Time off that runs into the next business date is rest and is left to daily rest.

Jurisdiction: all. Affects: breaks.

## A14. Paid breaks are invisible

The rota has no field for a paid break, so a shift whose only break is paid is reported as having none. Unpaid minutes are one number, which the rule takes as a single break even if they were taken in parts. When they fall is unknown as well (A8). GOV.UK and Acas say a break should not come at the start or end of the day, and the rule cannot check that.

A paid break also counts toward a young worker's hours. GOV.UK says that breaks when no work is done are not part of the working week, so a 9 hour shift with a paid hour off is within the limit and still gets a finding.

Jurisdiction: all. Affects: breaks, young_hours.

## A15. One date decides the parameters

A rota is judged under the parameters in force on its first business date, unless the caller gives another date. If the law changed on 1 April, a rota that runs from 30 March to 5 April would be judged under the old figures for all seven days. Only the parameters are fixed this way. Age is still taken on the date of each shift (A2).

Jurisdiction: all. Affects: every rule.

## A16. Weeks start on Monday

Regulation 11(6), as made, starts a week at midnight between Sunday and Monday, and 11(4) uses that week unless an agreement sets another start. A rota does not show such an agreement, so the rule always uses Monday weeks, in the time zone of the rota. Regulation 5A(3) starts the week at the same midnight for a young worker's hours, and mentions no agreement. A shift belongs to the week it starts in. For weekly rest, the worker's age is taken on the first shift of the week.

The Irish Acts name no day on which a week starts. There the rules look at all seven, for a young worker's hours (A25) and for weekly rest (A29).

Jurisdiction: all. Affects: weekly_rest, young_hours.

## A17. A rest across Sunday midnight counts for both weeks

Regulation 11 asks for rest in each seven-day period, and read literally that would cut a rest in two at Sunday midnight. The rule measures the whole stretch and counts it for every week it overlaps, even by a minute. Someone who is off from Saturday 17:00 to Tuesday 09:00 has 64 hours of rest in both weeks. Cut at midnight it would be 31 hours and 33 hours, and a young worker would fall short in each. Only the edge of a declared period cuts a rest (A21).

Jurisdiction: all. Affects: weekly_rest.

## A18. The start of a fortnight is unknown

Regulation 11(2) lets an employer give an adult two rests of 24 hours, or one of 48, in each 14-day period. The rule uses these options only for an employee whose entry in the rota sets `fortnightly_rest`. Without it, the employer is taken not to have chosen them. The flag changes nothing for a young worker, who has no such option.

Even with the flag, a rota does not show which weeks pair up, which depends on when the employment began (11(5)). A week passes if it meets one of these options together with the week before or with the week after. The Irish Act has a similar option with its own order (A30).

Jurisdiction: all. Affects: weekly_rest.

## A19. Weekly rest may come on top of daily rest

Regulation 11(7) says that an adult's weekly rest does not include any part of their daily rest, except for objective, technical or organisational reasons. With 11 hours of daily rest added, 24 hours becomes 35. A rota does not show whether there is such a reason, so a week that passes only without the 11 hours is marked NEEDS_REVIEW. GOV.UK and Acas do not state this rule. GOV.UK does give 90 hours of rest a week on average, which is what 24 hours and six daily rests of 11 add up to. 11(7) does not mention young workers, so nothing is added to their 48 hours.

Ireland has the same rule for adults in section 13(2) of its 1997 Act, with much the same exceptions in 13(4), and nothing like it for young workers.

Jurisdiction: all. Affects: weekly_rest.

## A20. Time outside the rota

This applies to a rota that does not declare a period. It is taken to cover whole Monday weeks, from the week of its first shift to the week of its last, for everyone on it. A week that passes only because of free time outside them is marked NEEDS_REVIEW. An adult who works 09:00 to 17:00 on all seven days of a one-week rota is an example, because the rest that starts on Sunday afternoon may go on into Monday.

A VIOLATION therefore usually takes shifts in the weeks before and after as well. In a rota that declares a period, one complete week is enough (A21).

Jurisdiction: all. Affects: weekly_rest.

## A21. What a declared period means

A rota can declare a period, with a first and a last date that both belong to it. The rota is taken to be complete between them for everyone on it, so a day without a shift is a day off. A shift that starts on a business date outside the period makes the rota invalid, and no rule runs.

For a week that lies wholly inside the period, only rest inside the period counts. A free stretch is cut at the period's edges, even if the worker is also off on the day after. Someone who works 09:00 to 17:00 from Monday to Saturday in a one-week period has 31 hours of rest. For an adult that is enough for 24 and short of 35, so the week is marked NEEDS_REVIEW (A19). For a 17-year-old, who needs 48, it is a VIOLATION.

A week that sticks out of the period is doubtful, because its other days are unknown and may be free. It is marked NEEDS_REVIEW if the period does not show enough rest. A VIOLATION is possible only when a shift that starts inside the period lasts until the end of that week, which leaves nothing unknown after it.

An employee with fortnightly rest has the same doubt about a fortnight that sticks out (A18). For them, a week can be a VIOLATION only if the weeks before and after it are inside the period too.

Jurisdiction: all. Affects: weekly_rest.

## A22. How a young worker's hours are measured

Regulation 5A caps a young worker's working time at 8 hours a day and 40 a week. The rule takes each shift without its unpaid break and adds the shifts up, once for each business date (A11, A12) and once for each Monday week (A16). A total of exactly 8 or 40 hours passes.

Only shifts that start while the worker is a young worker count. Someone who turns 18 on a Thursday is judged on Monday to Wednesday of that week. Regulation 5A does not say how to count a week with a birthday in it.

Regulation 5A(4) asks the employer to take all reasonable steps to keep to the limits. The rule compares hours and cannot see what steps were taken. Night work by young workers has its own limits in regulation 6A, which are not modelled.

Jurisdiction: all. Affects: young_hours.

## A23. In Ireland 16 is the figure in the Act

Since 5 July 2002 the Protection of Young Persons (Employment) Act 1996 calls everyone under 16 a child, and everyone who is 16 or 17 a young person. The number does not stand in for anything there, so a finding for a 16-year-old in Ireland can be a VIOLATION where the same finding in Great Britain needs review (A4). Before that date the limit was 16 or the school-leaving age, whichever was higher, and the entry for those years is UNVERIFIED.

Children of 14 and 15 may do light work under conditions of their own, which are not modelled (A1).

Jurisdiction: IE. Affects: every rule that depends on age.

## A24. Irish exceptions that a rota does not show

As in Great Britain (A10), a finding can describe a lawful rota. Section 4 of the Organisation of Working Time Act 1997 sets daily and weekly rest aside when a shift worker changes shift and cannot take the rest, and for work spread out over the day. It also lets regulations and approved collective agreements replace rest and breaks. Section 5 does the same for emergencies. An employee then has to get equivalent rest at another time.

For workers of 16 and 17, S.I. 579/2026 lets employers in the food and beverage services sector depart from the limits on hours and daily rest, if the work ends by 23:00 and a list of conditions is met. The Workplace Relations Commission describes it more narrowly. On its page the new rule is about working until 23:00, and the existing protection of hours and rest stays. A rota does not name a sector, so a finding for a young worker stays a VIOLATION. The 1996 Act allows licences and other regulations with exceptions too.

Some Irish duties are not checked at all. Weekly rest has to include a Sunday unless the contract says otherwise. A break at the end of the day does not count. Shop workers whose hours include 11:30 to 14:30 get an hour under S.I. 57/1998. Young workers may not work between 22:00 and 06:00 in general, and this night limit is missing here as it is for Great Britain (A22).

Jurisdiction: IE. Affects: daily_rest, breaks, weekly_rest, young_hours.

## A25. Forty hours in any week

The 1996 Act allows a young worker 40 hours "in any week" and defines a week as "a period of 7 consecutive days". The rule takes the definition at its word and adds up every seven days in a row. More than 40 hours in one of them is a VIOLATION. A 17-year-old who works 8 hours a day from Wednesday to Sunday, and again from Monday to Friday, has 56 hours in the seven days from Wednesday. In Great Britain the same shifts pass, because each Monday week has 40 (A16).

Seven days that overlap and are all over the limit are one finding, which names those with the most hours.

Jurisdiction: IE. Affects: young_hours.

## A26. Two short breaks in Ireland

Section 12 of the 1997 Act asks for a break of 15 minutes after 4 hours 30 minutes, and for one of 30 after 6 hours, which "may include" the first. That can mean that a second break of 15 minutes completes the 30, or that one break of 30 serves for both. The Workplace Relations Commission repeats the words without settling it. An adult whose breaks are long enough only when added together is marked NEEDS_REVIEW, where the same day in Great Britain is a VIOLATION (A13).

Section 6(1)(e) of the 1996 Act asks for 30 consecutive minutes for a young worker. It leaves out the "if possible" of the Directive and of Great Britain's Regulations, so two breaks of 15 minutes are a VIOLATION.

Jurisdiction: IE. Affects: breaks.

## A27. A day or a stretch of work in Ireland

Both Irish Acts speak of "a period" of work of more than 4 hours 30 minutes, where Great Britain's Regulations speak of daily working time (A11). Read closely, someone who works from 09:00 to 14:00 without a break has gone without one that was due, even if the next shift that day starts four hours later. The Workplace Relations Commission says that a break is due "where more than 4½ hours have been worked", and that also fits a day added up.

The rule adds up the day first, as it does for Great Britain, and a shortfall there is a VIOLATION. If the day passes, it looks at each stretch of work between two gaps that are long enough to be the break. A stretch without a break that its own length calls for is marked NEEDS_REVIEW.

A rota does not say when in a shift the break falls (A14), so a single shift passes if its break is long enough. One break in a shift of ten hours leaves more than 4 hours 30 minutes on one side of it, wherever it falls. The rule does not report that. The Commission's page does not ask for a second break.

Jurisdiction: IE. Affects: breaks.

## A28. Two days off for a young worker in Ireland

Section 6(1)(d) of the 1996 Act gives a young worker 2 days of rest in any 7, which "shall, as far as is practicable, be consecutive". A rota does not show what was practicable. A week with two separate rests of 24 hours is therefore marked NEEDS_REVIEW, and one with less falls short, which A29 turns into a finding. Both rests have to lie inside the week in full, unlike other rests (A17). Otherwise a worker with one fixed day off would have two each week, because the rest around it touches the next week too. Great Britain asks for 48 hours in one piece and has its exceptions elsewhere (A10).

The rule counts 2 days as 48 hours. The Act defines a day as 24 hours from midnight, and read literally, someone who is off from Friday 17:00 to Sunday 17:00 has had only Saturday. Such a week passes, as it does for Great Britain.

Jurisdiction: IE. Affects: weekly_rest.

## A29. When seven days begin in Ireland

Section 13(2) of the 1997 Act asks for a rest "in each period of 7 days", and section 6(1)(d) of the 1996 Act for two days "in any period of 7 days". Neither says on which day a period starts. The Directives behind them use the words "seven-day period", and according to the EU court's press release on case C-306/16, the rest of an adult may fall on any day within it. I could not open the judgment itself. Someone can therefore work more than six days in a row lawfully if the periods happen to divide in the right place.

The rule tries all seven days. A run of weeks without enough rest is one finding. It is a VIOLATION if the run holds such a week for every possible first day, so that no way of counting makes the rota lawful, and otherwise a NEEDS_REVIEW. An adult who works 09:00 to 17:00 every day gets a NEEDS_REVIEW after nine days in a row and a VIOLATION after fifteen. A rest that touches a week counts for it (A17), which is why it takes nine days and not seven. In a rota that declares a period, seven days are enough for the one and fourteen for the other if they fill it.

Weeks that start on a Monday are judged as in Great Britain, even if the rota shows only part of them (A21). The other six starts count only for weeks that the rota covers in full. Otherwise the first and last days of every rota would need review.

"Any period" in the 1996 Act can also be read as every seven days in a row, and then one such week would already break the law. That reading gives a NEEDS_REVIEW here. For hours of work the Act leaves less room, because it defines the week itself (A25).

Jurisdiction: IE. Affects: weekly_rest.

## A30. Rest in lieu in Ireland

Section 13(3) lets an employer leave out an adult's weekly rest and give two rests of 24 hours in the next period of seven days. The rule treats this like the fortnight of Great Britain (A18). It needs `fortnightly_rest` in the rota, and it accepts the two rests in the week before as well as in the week after. An Irish week whose only extra rest came earlier therefore passes, although the Act does not allow it. Two rests in a row are one stretch of 48 hours, so the configuration lists that too.

Jurisdiction: IE. Affects: weekly_rest.
