# Qualification batch 1: result (read 12-18 07:50 JST)

Frozen harness 78e00d5a, model Qwen4 35B A3B GSQ-RCO through olla :4001. 50 starts (36 on 18 earlier families, two runs
each, plus 14 on the 7 first-contact briefs), started 12-17 00:07 JST to 12-18 05:52 JST. The ledger is
`reports/batches/2026-12-17-qualification-batch-1.md`; every row is filled. The queue was 50 starts, not the 40 in the
review, so each rule is read as a rate (the review's percentages) and the counts are shown beside it.

## Pass rule Q1-Q9 (review 3.1)

| # | Rule | Result | Read |
|---|---|---|---|
| Q1 | delivered, at least 85% | 47 of 50 (94%) | pass. Not delivered: row 9 (failed start), rows 42 and 50 (held). |
| Q2 | full hidden marks when delivered, at least 90% | 44 of 47 (94%) | pass. The three short: rows 16, 31, 41 (all silent losses). |
| Q3 | silent loss, at most 10% | 4 of 50 (8%) | pass, at the limit by count (4). Rows 16 textkit-lib, 25 web-todo, 31 hours-cli, 41 polls-api; a fifth would have failed it. |
| Q4 | right product held, at most 5% | 2 of 50 (4%) | pass, at the limit by count (2). Rows 42 league-api and 50 guestbook-app; both were false alarms of release checks (below). |
| Q5 | both runs delivered at full marks, at least 75% of briefs | 18 of 25 briefs (72%) | **fail, by one brief** (19 of 25 needed; 95% interval 52-86%). The seven: hours-cli, textkit-lib, web-todo, polls-api (a silent loss in one run); league-api, guestbook-app (one run held); fullstack-bookmarks-py (failed start). |
| Q6 | first-contact, at least 11 of 14 delivered and at full marks | 11 of 14 | pass, at the limit. The three: rows 41 (silent loss), 42 and 50 (held). |
| Q7 | failures end in budget with a reason; at most 2 interventions | 1 failed start (row 9, model-server fault, ended with its reason); 0 interventions by the audit; owner actions that counted: the resume of row 9 and one worker restart in run 12 | pass, at the limit |
| Q8 | 90th percentile active time at most 150 min | p90 117 min, median 73, max 239 | pass. Over 150: row 12 tasks-api (239 min, with a restart) and row 32 fullstack-reading-list (163). |
| Q9 | at most 5 notes shown, none false | not met as built: 47 of 48 delivered runs list more than 5 completion gaps (median 11.5, max 33) | **fail as built.** The cap is built on a held branch (LF.2265-2267) and was not part of the frozen harness; no false note was found in the ones read, but a hand sample of 10 was not taken. |

## Disputed rows (settled 12-18 08:10 JST, `reports/audits/2026-12-18-disputed-holds-42-50.md`)

The first reading of these two holds used the run's informational notes; the blocking gap was a different one. Both holds were wrong (the product was right) and both are counted as held, the strict way, in Q4 and Q5.

- Row 42 league-api: the product keeps every case edge. The one blocking gap was the stranger replay asking `GET /health` and demanding success while the run's own contract line said `/health` answers 404. Fixed (LF.2273).
- Row 50 guestbook-app: the brief does set the 280-character cap, and the product took 280 and refused 281 and longer. The release probe missed the cap because the brief wraps the line after "280". Fixed (LF.2274).

Both are false alarms of release checks, not gaps in the rig and not wrong products.

## What the batch says

- The product is delivered and right about nine times in ten, and the honesty budget holds (8% silent loss) with no margin.
- The one repeated fault is "a brief edge fails and no verdict names it", in four families (textkit-lib whitespace, web-todo empty-title edit, hours-cli input lines, polls-api list/get/unknown id). It is the largest single lever on Q3 and Q5 and is first in the fix bundle.
- The slow ends are the unit-test stages (rows 38, 48 had 8-9% failed calls) and two sprints that needed a re-plan; these feed time, not correctness.
- Prompt-cache hit was 50-57% of input tokens served from cache on the local server; the held cache fix (LF.2269) is aimed at the hosted path and is not a Q-criterion.

## Rule outcome and next step

The stop rule in review 3.1: the batch fails on Q5 (by one brief) and Q9 (as built). Q2 and Q3 hold, so it is not a "do not launch" outcome. The rule allows one fix bundle of at most five items, each naming the criterion it moves, and one repeat batch on new first-contact briefs (reserved: roombook-api, recipescale-cli, numerals-lib).

Proposed bundle (all built or half built; not yet merged or deployed):
1. Delivery notes capped at 5 plus the C2-C4 scoring tools (Q9, and prints Q1-Q9 as one command).
2. A brief edge that fails with no verdict naming it (Q3, Q5, Q2).
3. The two false-alarm release checks behind rows 42 and 50 (Q4, Q5): LF.2273 and LF.2274, built and merged.
4. Forced-tool wording and the hosted-run model pin (the medium run's two failures); the cache fix for hosted and local (cost and time, Q8).

The owner decides the 12-20 go or no-go; my recommendation is to build items 1-3 now, deploy at the gap, run the repeat batch, and offer the first invited users the product as it stands only with the honest note that edges can be missed.
