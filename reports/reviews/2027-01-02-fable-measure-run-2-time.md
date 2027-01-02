# Fable review of Measure run 2: time (2027-01-02)

One angle of the deep review of Measure run 2 (one frozen version, 5c8656ca, 2026-12-30 13:06 to 2027-01-02 21:57 JST).
Read-only; nothing was started, scored or deployed and no model was called. Times are JST. It covers the 156 small-brief
runs (39 briefs, four runs each). The medium runs were used only to count the calls in flight on the server.

## The answer

1. **Half of every run's minutes is the shared server, and that half is a choice, not a fault.** The 156 runs took 17,554
   active minutes. Their model calls, at the speed the server gives one call alone, add up to 8,507 minutes (48%). Another
   2,241 minutes (13%) had no model call open (the suite running, the product starting, tools). The rest, about 6,800
   minutes (39%; the harness's own clock says 7,627), is calls slowed by the other runs. Eight runs at once finish about 30%
   more work an hour than four, and each run takes about one and a half times as long.
2. **The harness's own time does not go where the product is written.** Of the model time, writing the product (drafting
   and builders) is 11%. The specification and its review are 25%, the locked suite 22%, the lead's plans 15%, fixing 14%,
   the other reviews 8%. 43% of a run's minutes pass before the suite is locked; the first build is 13%.
3. **27% of all minutes (4,736) come after the product first passed its whole locked suite.** A run that goes straight from
   there to release needs about 5 minutes. 92 of 141 runs did not: the lead planned again on review findings, or the release
   was held. Those runs ended with every hidden test passed in 90 of 92 cases, as the straight ones did (48 of 49).
4. **What separates a brief's slowest run from its fastest is the harness's own extra work, not the server.** The slowest
   took a median of 2.2 times the fastest (1.2 to 5.2). Two thirds of that spread is more model work, and 64% of the extra
   work is in fixing and re-planning after the first test round.
5. **The Fix batch goes for one of the five largest items.** It removes a known cause of plans written twice (LF.2528 to
   LF.2530). Bundle D (the fixing loop) is a correctness bundle and will move little time. The cache changes can recover at
   most a few percent of minutes, because four fifths of the model's work is writing output, not reading input.
6. **Halving the harness's own time is within reach only with the item the batch does not have:** a product that passes
   its locked suite goes to release in one pass. With a specification revised by edits, one plan written once, and suite
   review rounds that end when they settle nothing, the measured total is about 40% of the model work.

## How I measured (all reproduced by me unless marked)

- Every model call of the 188 runs of the period, read once from the transcripts in the worker (47,001 calls: start, end,
  input, cached input, output and reasoning tokens), with each run's decisions, defect records, harness steps, tool calls
  and the suite's pass/fail history (`.harness/acceptance-history.jsonl`). Joined with the records in `m2-rows.json`.
- My active minutes (17,591) and the KPI files' (17,554), waited (7,627), first pass (6,761) and later (9,870) agree.
- **Lone pace** is my estimate of the server serving one call alone: 5.6 ms an output token (16 long calls with nothing
  else in flight; 178 tokens a second) and 0.25 ms an uncached input token (79 calls). The frozen-week review found 5.0
  and 0.26. "Lone-pace minutes" are a run's calls costed at that pace, one after another. It is an estimate.
- A run's stages in time: before the lock (intake, specification, suite) ends at the first "lock it" decision; the first
  build ends at the first test round; fixing (fix rounds, re-plans, reviews) ends at the first release step.
- "First fully right" is the first run of the whole locked suite after the lock in which every test passed. It is the
  harness's own measure: the product at that moment was never put to the hidden tests (see "not settled").

## 1. Where the minutes go

| Stage | Active minutes | Share | Median a run | Lone-pace model minutes | Output tokens |
|---|---|---|---|---|---|
| Intake and stack | 748 | 4% | 5 | 366 | 3.5M |
| Specification and its review | 3,482 | 20% | 21 | 2,170 | 21.0M |
| Locked suite, to the first lock | 3,416 | 19% | 20 | 1,558 | 13.5M |
| First build | 2,373 | 13% | 13 | 1,088 | 8.6M |
| Fixing, re-plans and reviews | 6,213 | 35% | 29 | 2,785 | 23.8M |
| Release, with its holds | 1,359 | 8% | 1 (a tenth of runs over 30) | 540 | 4.6M |

Model time by role (16,631 call-minutes, side-by-side calls each counted): architect 20.5%, suite author 16.5%, lead
14.7%, fixers 14.3%, builders and drafting 11.4%, design review 4.3%, suite review 3.7%, milestone and security reviews
5.3%. Of 74.9M output tokens, 42.4M (57%) are reasoning.

Example I opened (accesslog-cli, queue line 151, 01-02 17:17 JST, 86 minutes, 9/9): the suite was locked at minute 55,
the ten files of the product were drafted in 5 minutes, the suite was green at minute 65, and release came at minute 86.

## 2. The server's share, kept apart

- A mean of 5.7 model calls were in flight while any was (67 busy hours of 82; the owner's pause of 12-31 is the gap).
- Output of one call: 152 tokens a second alone, 98 at four in flight, 75 at six, 63 at eight. The server's total: 392,
  448 and 508. So total output still rises with load, unlike the frozen week, when it was flat from four.
- Every run was stretched about alike: active minutes are 1.3 to 2.8 times lone-pace minutes, and the stretch follows the
  calls in flight (correlation 0.74). Inside a brief, 68% of the spread of minutes is the amount of work, 20% the stretch.
- So the figure to judge the harness by is lone-pace minutes: median 49 a run, nine in ten under 85, longest 142.
  A run alone on the server would take about that plus 10 to 15 minutes of suite runs and tools.
- Could not be separated: whether the 2,241 minutes outside model calls are also stretched by eight runs sharing the host.

## 3. Findings, by what they cost

### 3.1 After the product passes its locked suite, 4,736 minutes (27%)

- **Evidence.** 141 of 156 runs reached a fully green locked suite; the time after that moment is 4,736 active minutes
  (1,955 at lone pace), median 26 a run, a tenth of runs over 69. By what followed:

| What followed the first green suite | Runs | Minutes after | Median (of its two sub-groups) | Every hidden test | Called "delivered" |
|---|---|---|---|---|---|
| Straight to release (some with the suite locked again first) | 23 | 127 | 4 to 6 | 22 | 17 |
| Fixers only (unit tests, unnoticed changes) | 26 | 373 | 8 to 13 | 26 | 18 |
| The lead planned again on review findings, no hold | 55 | 2,157 | 26 to 40 | 54 | 39 |
| The release was held (41 holds) | 37 | 2,079 | 44 to 53 | 36 | 4 |

  The model time after green is reviews 1,157 call-minutes, fixers 963, lead 957, builders 573. In 15 runs the suite fell
  below green again. Thirds by minutes after green: every hidden test passed in 45 of 46, 46 of 46 and 46 of 48; quality
  checks lost 1, 0 and 4; "delivered" 31, 31 and 15. Longer is not better, and it is called worse.
- **Runs opened.** accesslog-cli line 151: green at 18:22, then the security review asked that a bytes field of 4,301
  digits not raise, and an advice review asked for another program name in the usage line; the lead planned, six files
  were drafted again, and all three reviews ran a second time. notes-api-ruby line 133 (250 minutes against 48 for the
  brief's fastest; 9/9): the suite passed 12 of 12 at 11:34, 99 minutes in, and stayed at 12 of 12 for 151 minutes
  through three full re-plans of 22 to 31 minutes each, fix rounds on unit tests, and two more review passes.
  fullstack-reading-list line 134: 224 minutes after green, and the work after green is where it lost two hidden tests.
- **Root cause.** A finding on a product that already passes is answered with the same machinery as a product that
  fails: a new plan for the sprint, builders, a test round and all reviews again. The findings are mostly hardening that
  no brief sentence and no score asks for, so the loop has no measure that tells it to stop.
- **What the batch does.** LF.2510 stops answered findings being listed as open (verdict, not time). LF.2520 to LF.2522
  remove false broken-contract holds. LF.2514 and LF.2515 make a hold's plan reach a builder, which is right and adds
  work. `RELEASE_HOLD_ONE_FIXER` (LF.2523) is the right shape but is off and covers a failing replay only: 8 of the 41
  holds. The 30 holds on "open review findings of a gating severity" and the 55 re-plans without a hold are untouched.
- **Recommended.** Behind one switch, as an arm: while every locked test passes and the product starts, a review finding
  goes to one fixer, limited to the files the finding names, with the locked suite run after it; it is kept if the suite
  stays green and put back if not. The sprint is planned again only when a locked test fails or the product does not
  start. Reviews run again only on the files that changed. What is not fixed is named in the delivery.
- **How to tell.** Minutes after the first green suite fall from a median of 26 toward 10; lead plans a run fall from
  2.1; every hidden test and the quality checks hold within the range of this run (151 of 156, 980 of 996); the share
  of fully right products called "delivered" rises.
- **What could go wrong.** A review finding that is a real fault needing more than one file; the arm must show the
  quality checks do not fall. A fixer on a green product can break it (15 runs fell below green here), so the put-back
  must be strict.

### 3.2 The specification is written twice: 2,533 call-minutes (15%) for the review and the second writing

- **Evidence.** Before the design review the architect wrote 8.0M output tokens (1,592 call-minutes, median 47,000
  tokens a run). After it, 9.4M (1,814 call-minutes, median 61,000), in 147 of 156 runs. The review itself is 719. In 92
  runs the review held nothing ("gating findings not held: about the document, not the product") and the architect
  still wrote 924 call-minutes of revision, which by design is not reviewed again. Runs opened: accesslog-cli line 151
  (first draft 7 minutes, review and two revisions 16); notes-api-ruby line 133 (50,252 tokens, then 53,700).
- **Root cause.** A revision is a second writing of the document with more reasoning (59% against 39%), whatever the
  size of the findings. All runs get it, so this run cannot show what it buys.
- **What the batch does.** LF.2525 to LF.2527, LF.2533, LF.2535 and LF.2536 remove false design findings, so fewer
  revisions will be held as product-breaking (64 runs here). LF.2456 lets the specification's parts share a cache key.
  The second writing itself stays.
- **Recommended.** Behind a switch: a revision is asked only for findings held as product-breaking, and is made as
  edits to the sections each finding names; findings about the document go to the record, not to the architect.
- **How to tell.** Architect output after the first review falls from 61,000 tokens a run to under 15,000; hidden and
  quality marks hold; defects traced to the specification (the batch's M2.46 kind) do not rise.
- **What could go wrong.** An edit that leaves two sections disagreeing; the existing cross-check of a revision
  (`design_revision_cross_checked`) must run on the edited document.

### 3.3 The lead's plans: 2,450 call-minutes (15%), each plan written 2.1 times

- **Evidence.** 333 plans in 156 runs, and 711 lead replies of 8,000 output tokens or more (a whole plan), 1,564
  call-minutes. 69 runs needed two or more writings a plan. Runs with one plan: median 70 active minutes, 33 of 46
  called delivered; with three or more: 134 minutes and over, 12 of 46. Opened: notes-api-ruby line 133, first plan: five
  writings of 16,000 to 19,000 tokens in 22 minutes, in two conversations. The cause I take from the filed entry M2.34
  (plans sent back over the suite's own files, 809 minutes); my count of extra writings (378, about 830 minutes) fits it.
- **What the batch does.** LF.2528 to LF.2530 remove that cause. This is the batch's one direct hit on a large time
  item, and it should work for the three kinds of file name it reads. Other reasons a plan is sent back remain.
- **Recommended.** Nothing new to build until measured. Then, if re-plans stay whole-plan writings (lead time after the
  first test round is 1,556 call-minutes): a re-plan writes only the orders that change.
- **How to tell.** Whole-plan replies a plan fall from 2.1 to near 1; lead call-minutes a run fall from 15.7 to under 10.

### 3.4 Suite review rounds that settle nothing: about 2,000 minutes (11%) after the first draft

- **Evidence.** The first draft of the suite took 1,400 active minutes, the review rounds and rewrites 2,017. 57 runs
  locked at round 5, and 129 of 156 first locks say "locked with these still open". Rounds do not make a stronger suite:
  inside a brief, rounds and the share of deliberate changes the suite notices are unrelated (correlation 0.0, 153
  runs; 0.66 at one or two rounds, 0.60 at five or more). Fixing time does not fall with more rounds either.
- **What the batch does.** Bundle B adds checks before the lock that read for specific wrong tests (LF.2477 to
  LF.2483). They should cut fixing on wrong locked tests (1,054 fix minutes started from the locked suite). They do not
  end rounds early.
- **Recommended.** Behind a switch: a round that closed none of the open points of the round before is the last.
- **How to tell.** Minutes from first draft to lock fall by a third; locked-suite mutation score and disputes hold.
- **What could go wrong.** A fifth round sometimes removes a test no product can pass; watch disputes a run.

### 3.5 What the model reads again and again: 1,586M input tokens for 75M written

- **Evidence.** 10.2M input tokens a run, 76.6% from the cache. By block of the requests: the project's memory 30%,
  the conversation 19%, the stage's request 18%, the specification 18%, tool descriptions 6.5%, the role text 5.7%.
  Builders sent 378M input tokens to write 4.0M. 14,170 file reads, and in the median run 62% of them read a path
  already read in that run (a suite file up to 13 times), because each author and review round is a new conversation.
- **What it costs in time.** Little. At lone pace the 371M uncached input tokens are 1,548 minutes, 18% of the model
  work; output is 82%. Of the uncached input, 107M is new text, and about 175M is the kinds the cache changes aim at
  (an opening that changed 70M, a first call of a conversation 69M, history rewritten 26M, evictions 6M, tools 5M).
- **What the batch does.** LF.2456 to LF.2459 and LF.2462 are on; `NOTES_KEPT_IN_PLACE` and
  `OLD_MESSAGES_FOLDED_WHEN_NEEDED` are off. If they recover half of the 175M, that is about 4% of the model work.
  They matter more for a paid model, where input is billed.
- **How to tell.** Uncached input tokens a run (2.4M now) and the cached share (76.6%), never minutes.

### 3.6 Fixing: 2,371 call-minutes (14%), a third of it ending in a fix

- **Evidence.** Of the fix minutes the KPI files place, 714 ended fixed, 928 left open, 146 put back, 400 with no
  outcome. 1,244 fixer visits, 116 wrote nothing. The slow-minus-fast difference inside a brief is 3,679 active minutes
  over the 39 briefs, 2,055 of them in this stage and 413 at release.
- **What the batch does.** Bundle D (LF.2500 to LF.2508) lets a fix reach the faulty file, stops the two-rounds stop
  firing too early, keeps right fixes from being undone by an unstable test, and closes findings measured gone. It is
  aimed at the lost pantry-api run and at honesty, rightly, and will move few minutes. Fixing time will fall through
  bundle B (fewer wrong locked tests) and through 3.1, not through bundle D.

## What would halve the time without losing quality

At lone pace a run is 54.5 minutes of model work on average. Estimated savings, which overlap in part:

| Change | Saving, share of model work | Standing |
|---|---|---|
| Green suite goes to release in one pass (3.1) | about 18% | not in the batch; needs an arm |
| Specification revised by edits, only for product-breaking findings (3.2) | about 8% | not in the batch; needs an arm |
| One writing a plan (3.3) | about 5% | in the batch (LF.2528 to LF.2530), unmeasured |
| Suite rounds end when they settle nothing (3.4) | about 5% | not in the batch; needs an arm |
| Cache changes (3.5) | about 4% | in the batch |

That is about 40%. The rest of a halving would have to come from reasoning (57% of output), which I would not cut
without an arm per stage. For the owner's clock, the other half is the number of runs at once: four instead of eight
would shorten each run by about a third and finish about a quarter fewer runs a day.

## What to remove or stop

- Stop judging time in active minutes. Use lone-pace (or paced) minutes and output tokens in the batch report, the arm
  comparison and the state file; active minutes of one brief ran from 48 to 250 on one version.
- Stop the whole-document revision after a design review that holds nothing (924 call-minutes in 92 runs).
- Stop repairing `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`. It acted in 6 of 78 runs, and LF.2501 and LF.2502 narrow
  it further. The minutes it was built for are in re-plans and holds on green products, which it never sees. Remove it.
- Stop expecting the cache changes to shorten runs; keep them for tokens.
- Do not add more checks that can hold a release until 3.1 is measured: 37 held runs, 36 with every hidden test, 4 "delivered".

## What I could not settle

- Whether the product at its first green suite would already have passed every hidden test. Nothing scored it there.
  The straight-to-release runs (22 of 23 full marks) are the cleaner products, so they do not prove it.
- What the second writing of the specification buys: every run had one.
- The lone pace rests on 16 long calls; the input pace on 79. Runs outside the 188 are not in the calls in flight.
- Why plans were written again beyond the cause in M2.34: the refusals are not in the records I read.
- The medium briefs: not measured here.
- "First fully right" can be a green run of a suite that was locked again later (60 runs had a later lock).
