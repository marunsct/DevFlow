# Fable review of the frozen week: time and efficiency (2026-12-30)

One angle of the deep review the owner asked for on 12-29. Read-only. Times are JST.

## 1. The answer in short

1. **Run minutes this week measured the model server more than the harness.** A small brief took a median of 145
   active minutes. Its model calls, at the speed the server gives one call alone, add up to a median of 55 minutes.
   About 65% of all model-call time (620 of 954 call-hours) was the server being shared, not work.
2. **Waiting on the model is still counted as build time almost everywhere.** The paced clock (LF.2371) is live since
   12-25 09:01 and is used only by the two budgets. The KPI file, the ledger, `STATE.md`, the product reviews and
   `loop.sh arms analyse` all still use active minutes with the waits inside. And the paced clock takes off only 31%
   of active time (293 of 938 hours), about half of the real cost of sharing, because it measures "the model's own
   pace" from a run that never saw an idle server.
3. **The server was full nearly all week.** More than 4 model calls were in flight during 72% of the time any call
   was in flight, more than 8 during 23%. Total output per second stops growing at about 4 calls in flight, so every
   run above that only made the others slower. 60 calls were refused with "server is busy, queue_full".
4. **A longer run does not buy a better product.** Across 300 small runs, minutes and hidden score are unrelated
   (rank correlation -0.01). The slowest quarter of runs, relative to their family, passed every hidden test in 73 of
   75 runs; the fastest quarter in 71 of 75. Ten of the eleven runs stopped for budget had already passed every
   hidden test.
5. **The waste the KPIs were built to catch is now small.** Identical calls 2.8%, tool failures 2.2%, replies lost to
   length 15 in the week. The time goes elsewhere: fixing that closes nothing (43% of fix rounds), one-file rewrites
   that reason for 18,000 tokens before writing, the specification (18% of model time), and the lead's re-plans.
6. **`loop.sh arms analyse` reports a time cost for all four arms that is not there.** Its "off" side holds 450 to
   820 runs, so it includes runs from before the week, when fewer runs shared the server. Inside the week, on against
   off: arm A is time-neutral, arm E saves 12% of output tokens, C and D are neutral.

## 2. What I measured, and how

- 317 scored runs created at or after 12-23 08:55 (`data/bench/*.json`, `started_at`): 300 small-brief runs in 39
  families and 17 medium runs. KPI totals in section 5 were taken when 316 of them had a KPI file.
- Their transcripts in the worker (`/app/data/transcripts/`), read once each: every model call's start, end and
  token counts (79,689 calls), tool time, harness steps, and the records for budgets, outages, candidates and
  strengthening. The paced clock was recomputed for each run with the harness's own
  `sprint_time_budget.run_clock`.
- "In flight" is the number of model calls open at one moment across all 317 runs. Runs outside this set (unscored
  starts, any run of the owner's) are not counted, so the figures are a lower bound.
- "Lone pace" is my estimate of the server serving one call alone: 5.0 ms an output token (median of 45 long calls
  answered with at most 1.3 calls in flight, 196 tokens a second) and 0.26 ms an uncached input token (640 calls).
  "Lone-pace minutes" is a run's calls costed at that pace. It is an estimate, not a record.
- The harness commit was not one: 57de4b64 (30 runs), 1c95d483 (18), b8430861 (6), c25e5891 (69), cba9b18e (163),
  30c00827 (30); 29 runs are marked mixed. The first four (123 runs) have no paced clock.

## 3. Minutes per family and overall

| | Runs | Active median | Middle half | 90th | Longest | Wall median | Paced median | Lone-pace median |
|---|---|---|---|---|---|---|---|---|
| Small briefs | 300 | 145 | 94-216 | 269 | 611 | 149 | 99 | 55 |
| Medium briefs | 17 | 401 | 346-505 | 723 | 963 | 430 | 286 | 157 |
| All | 317 | 149 | 98-231 | 306 | 963 | 154 | 104 | 56 |

- Totals: 994 wall hours, 937 active hours. Recorded pauses 49.5 hours in 56 runs; silences over ten minutes 54.6
  hours in 31 runs (the two overlap; together they are the 57 hours between wall and active). No run waited at a
  person's gate (gate wait 0 in 317). Most paused time is five host or memory incidents: web-todo-react 581 minutes,
  notes-api-rust 365, guestbook-app 364, notes-api-falcon 360, medium-2 262.
- Spread inside a family is large: the slowest run of a family took a median of 4.1 times its fastest (1.7 to 10.4
  times). At lone pace the same ratio is 2.6. So more than a third of the spread is the server's load on the day.

Per family, slowest first. "Paused + silent" is the family's total; the other columns are medians in minutes.

| Family | Runs | Active median (min-max) | Wall median | Paced median | Lone-pace model median | Paused + silent, total | Full hidden |
|---|---|---|---|---|---|---|---|
| medium-1 | 9 | 482 (276-963) | 493 | 349 | 157 | 74 | 7/9 |
| medium-2 | 8 | 371 (152-505) | 408 | 282 | 151 | 359 | 3/8 |
| notes-api-ruby | 7 | 249 (90-559) | 249 | 176 | 81 | 12 | 7/7 |
| notes-api-stale-knowledge | 8 | 223 (84-304) | 228 | 138 | 56 | 12 | 8/8 |
| signups-api | 8 | 216 (69-354) | 216 | 143 | 67 | 1 | 7/8 |
| notes-api-falcon | 8 | 214 (149-254) | 216 | 153 | 66 | 387 | 7/8 |
| guestbook-app | 7 | 208 (105-374) | 216 | 139 | 64 | 391 | 6/7 |
| fullstack-reading-list | 8 | 207 (134-310) | 207 | 150 | 85 | 21 | 7/8 |
| notes-api-rust | 8 | 202 (93-306) | 209 | 142 | 59 | 407 | 8/8 |
| tasks-api | 7 | 202 (105-248) | 202 | 138 | 66 | 4 | 7/7 |
| fullstack-bookmarks | 7 | 198 (98-404) | 198 | 152 | 61 | 2 | 7/7 |
| notes-api-java | 8 | 185 (94-263) | 202 | 136 | 59 | 120 | 8/8 |
| pantry-api | 8 | 178 (64-275) | 184 | 121 | 63 | 12 | 7/8 |
| expenses-api | 7 | 170 (67-275) | 182 | 117 | 55 | 146 | 6/7 |
| polls-api | 8 | 170 (98-401) | 170 | 124 | 69 | 36 | 8/8 |
| dupes-cli | 8 | 169 (62-277) | 193 | 113 | 63 | 239 | 7/8 |
| shortlinks-api | 8 | 166 (67-283) | 166 | 110 | 51 | 0 | 8/8 |
| notes-api-csharp | 8 | 160 (101-407) | 172 | 125 | 50 | 225 | 8/8 |
| web-todo | 8 | 158 (82-424) | 159 | 111 | 55 | 53 | 7/8 |
| csvsum-cli | 8 | 156 (55-393) | 156 | 105 | 57 | 10 | 8/8 |
| web-todo-react | 8 | 155 (78-259) | 158 | 98 | 51 | 581 | 8/8 |
| fullstack-bookmarks-py | 7 | 154 (112-415) | 154 | 118 | 66 | 54 | 7/7 |
| splitbill-cli | 8 | 152 (48-251) | 152 | 98 | 47 | 26 | 7/8 |
| roombook-api | 8 | 150 (73-409) | 152 | 116 | 59 | 5 | 8/8 |
| openhours-lib | 8 | 148 (94-256) | 148 | 108 | 71 | 0 | 7/8 |
| notes-api-hono | 7 | 144 (66-216) | 148 | 98 | 37 | 29 | 7/7 |
| league-api | 7 | 137 (107-282) | 137 | 104 | 70 | 2 | 5/7 |
| notes-api-php | 8 | 130 (71-324) | 135 | 90 | 49 | 71 | 8/8 |
| tipsplit-page | 8 | 128 (59-611) | 128 | 94 | 40 | 0 | 7/8 |
| tasks-api-change | 7 | 121 (34-267) | 121 | 82 | 45 | 0 | 7/7 |
| wordstats-cli | 8 | 119 (32-174) | 123 | 76 | 41 | 10 | 7/8 |
| hours-cli | 7 | 113 (45-214) | 113 | 72 | 37 | 11 | 7/7 |
| notes-api-go | 8 | 111 (74-254) | 111 | 86 | 52 | 3 | 8/8 |
| notes-api-change | 7 | 110 (68-227) | 110 | 82 | 46 | 6 | 7/7 |
| notes-api-js | 7 | 102 (80-179) | 102 | 68 | 50 | 4 | 7/7 |
| notes-api | 8 | 100 (48-258) | 100 | 69 | 38 | 6 | 7/8 |
| isbn-lib | 8 | 95 (49-251) | 95 | 64 | 38 | 0 | 8/8 |
| accesslog-cli | 8 | 86 (41-140) | 91 | 62 | 38 | 10 | 8/8 |
| recipescale-cli | 8 | 83 (44-190) | 83 | 59 | 37 | 0 | 8/8 |
| numerals-lib | 8 | 67 (24-156) | 81 | 49 | 23 | 88 | 6/8 |
| textkit-lib | 8 | 58 (27-135) | 58 | 38 | 20 | 33 | 8/8 |

By start day, small runs only. Output tokens per run hardly move; minutes move by a factor of three.

| Start day | Runs | Median active | Against family median | Median paced | Median output tokens | Calls in flight that day (mean) | Mean hidden |
|---|---|---|---|---|---|---|---|
| 12-23 | 45 | 180 | 1.12 | 115 | 523k | 9.0 | 0.967 |
| 12-24 | 65 | 182 | 1.16 | 129 | 493k | 9.7 | 0.985 |
| 12-25 | 42 | 96 | 0.68 | 71 | 460k | 5.5 | 0.946 |
| 12-26 | 40 | 83 | 0.56 | 63 | 499k | 3.2 | 0.969 |
| 12-27 | 27 | 198 | 1.15 | 124 | 517k | 5.2 | 1.000 |
| 12-28 | 27 | 251 | 1.63 | 145 | 537k | 6.3 | 0.958 |
| 12-29 | 42 | 114 | 0.81 | 84 | 536k | 5.5 | 0.971 |
| 12-30 | 12 | 124 | 0.67 | 94 | 528k | 4.7 | 0.906 |

Paced minutes double between 12-26 and 12-28 for the same work. That is the proof that the paced clock still
carries the server's load.

## 4. Where the time goes, by stage

Wall time of the 317 transcripts (1,023 hours end to end): a model call in flight 856 hours (84%); tools alone 29
hours (3%); neither 138 hours (13%). Of the 138: 61 hours are silences over ten minutes; 37 hours are acceptance runs
starting and testing the product; about 14 hours are release and mutation probes; 16 hours carry no harness step.

Model time by stage family (summed call time, 954 hours; "lone" is the same calls at lone pace, 334 hours):

| Stage | Calls | Hours | Share | Lone hours | Output tokens | Runs with it | Median minutes a run |
|---|---|---|---|---|---|---|---|
| Defect fixing | 9,933 | 187.9 | 19.7% | 61.8 | 36.6M | 290 | 20 |
| Specification (architect) | 7,420 | 174.0 | 18.2% | 67.3 | 43.5M | 317 | 28 |
| Acceptance suite authoring | 12,407 | 135.2 | 14.2% | 49.3 | 29.2M | 315 | 20 |
| Technical lead (plans) | 5,349 | 110.1 | 11.5% | 42.8 | 25.4M | 270 | 17 |
| Specialist builders | 17,325 | 73.3 | 7.7% | 20.7 | 6.1M | 260 | 12 |
| Drafting | 4,538 | 48.4 | 5.1% | 14.5 | 7.6M | 313 | 5 |
| Suite review | 8,763 | 45.3 | 4.7% | 10.8 | 2.3M | 313 | 5 |
| Suite strengthening (arm A) | 2,816 | 35.9 | 3.8% | 13.6 | 8.2M | 109 | 15 |
| Design review | 1,400 | 30.3 | 3.2% | 11.9 | 6.8M | 317 | 5 |
| Milestone review | 1,392 | 21.3 | 2.2% | 8.2 | 4.3M | 259 | 4 |
| Security review | 1,076 | 13.7 | 1.4% | 5.1 | 2.3M | 259 | 3 |
| All others | | 78.6 | 8.2% | | | | |

- Builders and drafting, the stages that write the product, are 13% of model time. The specification alone is 18%
  and 23% of all output tokens, at 23 calls a run. The 12-22 review found the same shape (29% of output); arm E has
  moved it (section 8).
- The second pass is still larger than the first: 31,322 second-pass minutes against 23,413 first-pass (57%).
  Estimated reasoning is 28,724 of 55,841 active minutes (51%); the median run's output is 56% reasoning.

## 5. The waste the KPIs flag

From `data/kpi/*.json` (316 runs: 78,734 model calls, 71,484 tool calls, 186M output tokens).

| Waste | Week total | Rate | Where most of it is |
|---|---|---|---|
| Identical calls | 1,987 | 2.8% of tool calls | builders 1,306, technical lead 406, suite review 155 |
| Redundant reads | 1,508 | 2.1% of tool calls | suite review 786, builders 548 |
| Tool failures | 1,582 | 2.2% of tool calls | builders 698, suite review 260, suite authoring 241, fixing 182 |
| Replies lost to length | 15 in 14 runs | 0.19% of output | architect 11, technical lead 3, drafting 1 |
| Salvaged replies | 55 | | 47 needed another call, 7 were cut again |
| Documentation lookups refused or empty | 49 of 106 `read_docs` calls | 46% | architect and stack selector only |
| Reverted fixes | 181 | 472 fix minutes | defect fixing |
| Defects left open (events) | 1,216 against 553 fixed | | defect fixing |
| Fix rounds that closed nothing | 353 of 826 | 1,459 of 3,373 minutes | defect fixing |
| Re-plans | 104 of 300 small runs had 3 or more lead plans | | technical lead |
| Strengthening that offered nothing | 43 of 135 (45 kept nothing) | 144 of 2,154 minutes | suite strengthening |

What the numbers say:

- **Mechanical waste is dealt with.** Identical calls, redundant reads, tool failures and lost replies together are
  a few percent of calls and well under 1% of output. Most "tool failures" are guards refusing a bad write, which is
  the guard working. I would stop spending fixes here.
- **Lookups cost no time** (209 calls in 74 runs, 26 minutes of tool time in the week). The 46% refused or empty
  rate on `read_docs` is a usefulness problem, not a time problem: 21 answers were "Nothing about ... was found",
  about 22 were a name the tool did not accept as a package ("'Go net/http' is not a framework or package name",
  "'sqlite-jdbc' is no Maven package name"), 6 were the stage's cap of 8. `look_up_package` answered 74 of 75 and
  `research` 28 of 28. In fixing, the lookup gate decided 626 times: 367 "not stuck", 141 "no error line", 108 looked
  up.
- **Strengthening that offers nothing is cheap** (144 minutes in the week). When it offers, it works: mutation score
  0.785 with arm A on against 0.630 off. Leave it alone.
- **Fixing is where the time is lost.** Ledger fix minutes: 9,804 in the week. Ended fixed: 2,253 (23%). Left open
  4,021, no outcome recorded 1,816, unverified 871, reverted 472. Of 2,730 times a defect was shown to a fixer, 556
  ended "fixed". 43% of fix rounds closed nothing.
- **The one-file rewrite is the most expensive single act.** Calls in the unnumbered `defect_fix` stage are the
  harness's own "Correct one file of this product" request and the candidate fixes built on it: at least 3,354
  calls and about 22M output tokens, 12% of the week's output. Each resends a request of about 100,000 tokens and,
  in the sample I opened, reasons for about 18,700 tokens before writing about 2,300. 324 of 2,099 rewrite replies
  changed nothing. Candidates were asked 286 times (1,254 calls) and one was kept 113 times (40%). Example:
  run-0710da6c, 12-28 11:38, ten such calls side by side, 205,250 output tokens, 66 minutes, nothing written.
- **Re-plans track time, not score.** One lead plan: median 101 active minutes, hidden mean 0.996 (88 runs). Three:
  199 minutes, 0.987 (58 runs). Four or more: 205 minutes, 0.921, 10 of 46 delivered clean. The technical lead made
  406 identical calls, the only planning stage with a real count.
- **Record gap.** On the fix-visit records, 5,872 of 9,805 visit minutes sit in the unnumbered stage with no
  outcome on the visit; the ledger column attributes most of them through the defect shown. The 12-22 review asked
  for a source and an outcome for every fix minute; 1,816 minutes still have no outcome and 735 no source.

## 6. Did runs wait for the model, and is the wait counted as build time?

**They waited, all week.**

| Calls in flight | Share of busy time | Median output tokens a second per call |
|---|---|---|
| 1 | 4% | 196 |
| 2 | 6% | 176 |
| 3 | 8% | 145 |
| 4 | 10% | 129 |
| 5 | 16% | 93 |
| 6 | 21% | 61 |
| 7-8 | 13% | 70-74 |
| 9-10 | 15% | 58 |
| 11 and more | 8% | 41-53 |

- Calls in flight times the rate per call is between about 360 and 580 tokens a second from 3 calls upward, with
  no rise (435 at 3, 514 at 4, 463 at 5, 363 at 6, 576 at 10). The server's total output is flat from about 4 calls on. A fifth run adds no throughput; it lengthens every run.
- 12-23 and 12-24 (ten runs at once): a mean of 9 to 10 calls in flight, more than 4 during 91% and 99% of the time.
- 12-27 and 12-28: the server reported 4 slots (29 runs on 12-28) or 1 slot (6 runs on 12-27) instead of 8, and
  gave about half the output at the same load (46 to 51 tokens a second per call at 5-6 in flight, against 90 to 113
  on other days). With six runs on it, cache evictions rose from 2-3% of uncached input to 34% on 12-28 (47.5M
  tokens re-read) and the cached share fell from 76% to 63%. Eight of the ten slowest small runs started on 12-27 or
  12-28. Cause of the half speed: unverified (the two host memory failures and the reboot of 12-27 precede it).
- The server refused calls outright: 60 "server is busy, queue_full" errors. 67 outages were waited out, 372 minutes
  in all. On 12-26, 88 waits on connection errors were given up after 882 minutes in all (the server was down).

**Is it counted as build time? In the budgets, partly not. Everywhere else, yes.**

- The whole-run and sprint budgets use the paced clock since cba9b18e (12-25 09:01). Before it, 8 runs were stopped
  on wall minutes; all 8 had passed every hidden test.
- The KPI file and ledger have no waited or paced column (`data/kpi/ledger.csv` header). Waited minutes are written
  to a transcript only when a budget stops a run (3 runs of 317). Plan item 20 point 7 ("the run record shows
  active, waited and paced minutes") is not done. So `STATE.md` ("370 active min"), the product reviews, the
  scorecard and `loop.sh arms analyse` all report minutes with the waits in them.
- The paced clock undercounts. It takes each run's fastest tenth of calls as "the model's own pace". Across the week
  that pace runs from 3.9 to 16.6 ms a token for the same model on the same server (median 5.7 on 12-26, 14.9 on
  12-28). A run that never meets an idle server calls the loaded pace its own. `REFERENCE_OUTPUT_PACE` (13.5 ms) was
  itself measured on loaded transcripts; the lone pace is about 5 ms. So the clock removed 293 hours where about 620
  were load, and on 12-28 it read the load as "a model 1.1 to 1.2 times slower".
- It still stops good runs. After the paced clock, three runs were stopped for budget: medium-1 run-57fbea11 (17/17
  hidden; "609 paced against 573"; 963 on the wall; about 280 minutes of model calls at lone pace), medium-1 run-aa6e6682 (17/17; 574
  against 529) and tipsplit-page run-8ef74567 (0/9; 383 against 379). Two of the three were finished products.
- What cannot be told from the records: how much of a call's time was queue and how much was slow decoding. The
  transcript holds request and reply times only. The server's own timings, where it reports them, and the time to
  the first streamed token are not recorded.

## 7. Does a longer run buy a better product?

No. Small runs, 300.

| Time against the family's median | Runs | Median active | Every hidden test passed | Mean mutation | Delivered clean | Silent losses |
|---|---|---|---|---|---|---|
| Fastest quarter (0.27-0.70) | 75 | 78 | 71 | 0.732 | 41 | 5 |
| Second (0.70-1.00) | 75 | 124 | 71 | 0.679 | 36 | 4 |
| Third (1.00-1.30) | 75 | 180 | 68 | 0.708 | 42 | 6 |
| Slowest (1.31-4.75) | 75 | 256 | 73 | 0.704 | 25 | 3 |

- Rank correlation of active minutes with hidden score: -0.01; with quality score +0.01; with mutation score -0.26
  raw and -0.04 inside families (simple products are both fast and easy to test).
- By verdict: delivered, median 124 minutes; with known defects 148; with cuts 165; not deliverable 185 (all 14
  passed every hidden test: 14 false alarms); ended failed or stopped 195 (11 of 17 passed every hidden test).
- By fixing: 1 to 3 fix stages, median 124 minutes, 70 of 72 full hidden, mutation 0.81. Ten or more fix stages:
  198 minutes, 41 of 42 full hidden, mutation 0.57, 11 of 42 delivered clean. The long tail is spent arguing with
  the suite and the release gate over products that already pass.
- In 24 of 39 families the slower half and the faster half scored the same; in 7 the slower half was higher, in 8
  lower.
- The slowest runs, and why (stage minutes from the transcripts; `loop.sh audit` read for the first two):
  - tipsplit-page run-8ef74567, 611 minutes, 0/9, stopped for budget: 335 minutes of fixing, 0 of 13 defects fixed,
    24 left open; seven writes refused because the page file was held as "test configuration the harness set up".
  - notes-api-ruby run-0710da6c, 559 minutes, 9/9: 285 minutes of fixing (1 fixed, 12 left open), 129 of lead plans.
  - web-todo run-38c706cf, 424 minutes, 10/10: fixing 149, lead plans 137; 5 fixed, 23 left open, 6 reverted.
  - fullstack-bookmarks-py run-f61ce41d, 415 minutes, 8/8 delivered: architect 137, strengthening 80; 64 evictions.
  - roombook-api run-f49eeea1, 409 minutes, 10/10, called not deliverable: 18 test rounds, 6 lead plans.
  - csvsum-cli run-a9c7701c, 393 minutes, 9/9, stopped for budget: 247 minutes of fixing, 0 fixed, 7 reverted.
  - medium-1 run-57fbea11, 963 minutes, 17/17, stopped for budget: fixing 309, lead plans 194, 3 of 28 fixed.
  All but roombook and csvsum started on 12-27 or 12-28, the half-speed days.

## 8. The arms and time

`loop.sh arms analyse` says second-pass minutes rise with every arm on (+13 to +25, three of four "clear of zero").
Its off side holds 452 to 820 runs against about 140 on, so it compares the week with earlier weeks. Inside the week
(300 small runs, on minus off within family, 39 families, 95% interval):

| Arm | Second-pass minutes | Output tokens a run | Lone-pace model minutes | Every hidden test passed |
|---|---|---|---|---|
| A strengthened before lock | -16 (-31 to -2) | +20k (-26k to +66k) | +1.5 (-3.2 to +6.1) | -5 pts (-10 to +1) |
| C findings close on a check | +2 (-15 to +19) | +14k (-36k to +65k) | +1.3 (-4.2 to +6.8) | 0 pts (-6 to +5) |
| D unit tests run when written | +2 (-13 to +17) | -4k (-46k to +38k) | 0.0 (-4.3 to +4.3) | +1 pt (-4 to +6) |
| E specification sized | -15 (-31 to +2) | -67k (-113k to -21k) | -7.0 (-12.0 to -1.9) | +3 pts (-3 to +8) |

- Arm E is a measured saving: 12% of a run's output tokens, 7 of 57 lone-pace model minutes, architect time 26
  against 36 minutes, with hidden score and mutation unchanged. It meets the owner's rule for an efficiency change.
- Arm A costs no time: 14 minutes of strengthening are paid back in fixing (23 against 37 minutes). Its hidden
  figure (-5 points, interval touching +1) belongs to the quality angle; I only flag it.
- Minutes in an arm comparison should be lone-pace minutes or output tokens, never wall or active minutes.

## 9. Earlier recommendations on time: built, and did they help?

| Recommendation (review) | State | Effect this week |
|---|---|---|
| Size the specification to the brief (12-22, item 6) | Built as arm E | Helps: -12% output, quality holds |
| A fix visit starts from one failing check; stop when two rounds change no test (12-22, item 5) | Arm C covers the first half; the stop rule I did not find in `docs/measuring.md` or the plan (unverified) | C neutral on time; 43% of fix rounds still close nothing |
| A source and an outcome for every fix minute (12-22, item 5; 12-10, B9) | Columns exist | 1,816 of 9,804 minutes still without an outcome |
| Waiting on the model is not build time (owner 12-24; plan item 20) | Points 1, 3, 4, 5 live; 2, 6, 7 open | Budgets partly; reports not at all |
| Runs at once sized from the server's slots (12-21 serving review, LF.2326) | Built, off, 0 runs measured; `MAX_CONCURRENT_RUNS` was set by hand to 10, then 6 | Not tried |
| Idle time from the operation (12-22, section 4) | Mean silence was 34 minutes a run | Now 10 minutes a run (54.6 hours over 317), mostly five incidents |

## 10. Cuts that are safe for quality, each behind a switch

| # | Cut | Why it is safe | How to measure |
|---|---|---|---|
| 1 | Runs at once equal to the calls the server serves at once, from an operator-declared number (the server lists 8 slots and serves 4) | Total output is flat above 4 calls in flight; nothing about a run changes but its queue | Alternate days at 4 and at 6 live runs: scored runs a day, wall minutes a run, cached share, evictions, refusals |
| 2 | End a sprint's fixing after two rounds in a row that close no defect and change no test's state; deliver with the defects named | Those rounds closed nothing by definition; hidden score does not move with fix rounds | Arm in the queue: every hidden and quality test passed must hold within 5 points; lone-pace minutes; verdict honesty |
| 3 | A step-sized reasoning budget for the one-file rewrite and its candidates | The request already names the file and the failure; 18,700 reasoning tokens precede 2,300 written | Arm: rewrite replies that change the file and pass their check, per rewrite; output tokens in fixing; hidden score |
| 4 | Candidate fixes sized from the calls the server serves at once, not the slots it lists | Fewer side-by-side calls on a full server; same candidates when there is room | Arm: candidates kept per asking (40% now), fix minutes, refusals |
| 5 | A third lead plan in one sprint only when a check has changed state since the last plan | 46 runs with four or more plans: 205 minutes, 10 delivered clean, hidden 0.921 | Arm: lead minutes at lone pace, hidden score, delivered share |
| 6 | Keep `SPECIFICATION_SIZED_TO_THE_BRIEF` on | Measured: section 8 | Already measured; watch architect output share (23%) |

Not worth a switch: identical calls, redundant reads, lookups, strengthening rounds with nothing to offer, lost
replies. Each is under 1% of the week's time.

## 11. What I did not verify

- That the server serves exactly 4 calls at once (taken from the brief). The transcripts show output flat from about
  4 calls in flight, which agrees. Runs recorded 8 slots (273 runs), 4 (38) or 1 (6).
- Queue time against slow decoding inside a call: not in the records.
- Calls from runs outside the 317 are missing from "in flight".
- The lone pace rests on 45 long calls with almost nothing else in flight. The 196 tokens a second agrees with the
  one-call row of the load table (53 calls).
- That every unnumbered `defect_fix` call is a rewrite or a candidate: read in one transcript; 563 of these calls
  have no message text recorded and are assumed the same from their request shape.
- Whether a "stop after rounds that change nothing" rule exists under another name.
- `loop.sh audit` was read for two of the slow runs; the others are explained from stage minutes only.
- Which runs are in the arm tool's off side; I infer earlier weeks from the counts (off 452 to 820, week off 151 to 154).

## What to build first

1. **Put waited, paced and lone-pace minutes in every run's record, and report those.** Build now (a measurement).
   - Evidence: no waited or paced column in the ledger; 3 of 317 runs carry waited minutes; reviews and `STATE.md`
     quote active minutes; active minutes for the same work ran 83 on 12-26 and 251 on 12-28.
   - General fix: the KPI writer calls the paced clock for every run and adds waited minutes, paced minutes, the pace
     used, and model minutes at the reference pace; the ledger, the state line, the scorecard and the review template
     show paced minutes beside active. Nothing is named for any engine.
   - Test that fails on the old code: a transcript of two overlapping slow calls gives a KPI with a waited-minutes
     value above zero and a ledger row with the new columns.
   - Expected effect: time figures that compare across days; every later item becomes measurable.

2. **Measure the model's pace across runs, not inside one run.** Build now (it is the owner's rule of 12-24, not yet
   met; plan item 20 points 2 and 6).
   - Evidence: "own pace" 3.9 to 16.6 ms a token for one model; clock took off 293 hours of about 620; two runs with
     17/17 hidden tests stopped for budget after the paced clock went live.
   - General fix: a rolling profile per model name and address, kept across runs: the fastest tenth of long calls
     seen in a recent window, or the generation rate the server reports where it reports one, or an operator-declared
     pace. A run's waits are measured against the profile; the reference pace and the fit bands are recalibrated on
     it. A pace slower than the profile is load, never "a slower model".
   - Test: a run whose every call takes 14 ms a token, with a profile of 5 ms, has more than half its call time
     counted as waited and a pace factor of 1. On the old code it has almost none and a factor above 1.
   - Expected effect: no finished product stopped for the server's load (10 of 11 budget stops this week); pair with
     item 4 so that a hopeless run still ends.

3. **Size the runs at once to what the server serves at once.** Measure behind `RUNS_SIZED_FROM_SERVER_SLOTS` with
   a declared number.
   - Evidence: more than 4 calls in flight 72% of busy time; output flat from 4 calls; 60 refusals; evictions 34% on
     12-28; ten runs at once preceded two host memory failures.
   - General fix: the limit comes from the operator-declared parallel count where the server's listed slots exceed
     what it serves at once; a hand-set `MAX_CONCURRENT_RUNS` above it is refused with a warning unless confirmed;
     a run's own side-by-side calls count against the same number.
   - Test: with a declared count of 4 and a hand-set 10, a fifth start waits and the warning is recorded. On the old
     code the hand-set number wins silently.
   - Expected effect: the same scored runs a day, each in roughly half the wall time (median near 70 to 80 minutes
     for a small brief), cached share back near 76%, fewer incidents. To be confirmed by alternating days.

4. **End fixing that is not closing anything.** Measure behind a switch, as an arm.
   - Evidence: 353 of 826 fix rounds closed nothing (1,459 minutes); fix minutes ending fixed 23%; runs with ten or
     more fix stages: 198 minutes, hidden 41 of 42, 11 delivered clean; tipsplit-page spent 335 minutes fixing
     nothing.
   - General fix: after two rounds in a row in which no defect closed and no check changed state, the sprint's
     fixing ends and the open defects are named in the delivery. Stated on checks and defects only.
   - Test: a scripted sprint whose two rounds change nothing goes to release at the third. On the old code it opens
     a third round.
   - Expected effect: second-pass time down by up to a third in the long tail; hidden score unchanged (must hold
     within 5 points); fewer "not deliverable" verdicts on products that pass.

5. **Hold the reasoning of the one-file rewrite, and size candidates to the server.** Measure behind a switch.
   - Evidence: at least 3,354 calls and about 22M output tokens (12% of the week); 324 of 2,099 rewrites changed
     nothing; candidates kept 113 of 286; ten side-by-side calls, 66 minutes, nothing written (run-0710da6c).
   - General fix: the rewrite request gets the step-sized reasoning budget other single-step requests have; the
     number of candidates comes from the declared parallel count less the calls in flight.
   - Test: a rewrite request is sent with a reasoning budget recorded; with a declared count of 4 and 3 calls in
     flight, no candidates are asked. On the old code neither holds.
   - Expected effect: fixing output down by a quarter or more; kept-candidate rate no lower than 40%.

6. **Make the arm tool compare inside the frozen period and on load-free measures.** Build now (a tool fix).
   - Evidence: the tool reports +13 to +25 second-pass minutes for all four arms; inside the week A is -16, E -15,
     C and D +2.
   - General fix: on and off runs come from the same queue and period; time is reported as output tokens and
     paced or reference-pace minutes; a comparison whose off side is mostly outside the period says so.
   - Test: given on runs from one week and off runs from two, the analysis uses only the shared week. On the old
     code it pools them.
   - Expected effect: no arm parked or kept on a time figure that is the calendar's.

7. **Keep `SPECIFICATION_SIZED_TO_THE_BRIEF` on.** Decide now; no build.
   - Evidence: -67k output tokens a run (-113k to -21k), -7 lone-pace minutes of 57, every hidden test passed +3
     points (-3 to +8), mutation 0.705 against 0.707, 146 runs on and 154 off in 39 families.
   - Expected effect: about 12% less output per run with no quality cost; the architect is still 23% of output, so
     the next cut there should be an arm of its own.

8. **Give every fix minute an outcome, including rewrites and candidates.** Build now (a measurement).
   - Evidence: 1,816 of 9,804 fix minutes without an outcome, 735 without a source; the rewrite and candidate visits
     carry no outcome on their own records.
   - General fix: a rewrite or candidate visit records the defect it served and how that defect ended, as the
     numbered fix stages do.
   - Test: a transcript with one candidate set that is not kept gives fix minutes under "left open", not under
     "none". On the old code they fall under "none".
   - Expected effect: items 4 and 5 can be judged in one batch.
