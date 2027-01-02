# Fable review of Measure run 2: larger products (the medium briefs, chains and change requests)

2027-01-02. One angle of the deep review of Measure run 2 (one frozen version, 5c8656ca, 12-30 13:06 to 01-02 21:57 JST,
`Qwen4 35B A3B GSQ-RCO`, frontier off). Read-only: nothing was started, stopped, scored or deployed. Times are JST.
"Reproduced" means I read the run's records, workspace or transcript myself; "from the review" means I take it from
`reports/product-reviews/`. "Active minutes" is the run's time less pauses; "paced minutes" is active time less the
time spent waiting for the shared model (eight runs shared it), so it is the fairer figure between runs.

## 1. The answer

1. **At this size the evidence supports building whole, and only that.** Whole: 9 of 9 runs passed every hidden test
   (medium-1 17/17 five times, medium-2 20/20 four times). Chained: 0 of 6 chains reached their last part. After two of
   three parts a chain had already used as much paced time as a whole build (section 3).
2. **The evidence does not say chaining is wrong.** No chain stopped because the cut was bad or because a part could
   not be built on the part before it. The two-part products were good: 16/17, 15/17, 19/20 and 17/20, with every lost
   test but one in the scope of the part never started. Six of the seven stops were the harness refusing to go on from
   a working part; the seventh was a memory kill.
3. **Both the stopping rule and the design are at fault, and the Fix batch repairs the first only case by case.** The
   rule: a chain goes on only when a part "completed with no blocking gap", which is the verdict meant for a product
   handed to a customer. Four of the seven stops had the part's locked suite fully green (82/82, 59/59, 47/47, 56/56)
   and were ended by a release check. The design: every part is a full run, so a three-part chain pays the whole
   lead-in three times and passes the release gate three times, and a part that fails is never tried again.
4. **The two medium briefs cannot show that chaining is worth it**, because whole builds already finish them. Its case
   rests on a size where whole fails, and no such brief exists in the benchmark. At twice this size the whole build's
   time budget breaks first (section 4), and the chain's own limit of three parts breaks with it.
5. **Recommendation:** keep chaining as the owner decided, but change what a part is before measuring it again: go on
   from a part whose handed-on interface is measured green, hold the customer verdict for the last part, try a failed
   part again once, and lift the three-part limit. Then measure on a brief about twice medium-1's size, whole against
   chained. `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART` is a useful small piece of this, with one fault to fix first
   (finding 3).

## 2. The runs (reproduced from `data/bench/`, `data/kpi/` and each workspace's `.harness/` records)

Whole builds. The fifth medium-1 run finished after the batch report was written; it is included.

| Brief | Active min (paced) | Hidden | Verdict | Locked suite at the end |
|---|---|---|---|---|
| medium-1 | 714 (386) | 17/17 | delivered with cuts | 67 / 0 failed |
| medium-1 | 673 (391) | 17/17 | delivered with known defects | 55 / 2 |
| medium-1 | 420 (305) | 17/17 | delivered with known defects | 93 / 0 |
| medium-1, started as a chain, cut refused | 427 (295) | 17/17 | delivered with known defects | 50 / 0 |
| medium-1 | 474 (288) | 17/17 | delivered | 59 / 0 |
| medium-2 | 731 (364) | 20/20 | **not deliverable** | 55 / 2 |
| medium-2 | 304 (202) | 20/20 | **not deliverable** | 38 / 3 |
| medium-2 | 560 (409) | 20/20, quality 5/6 | **not deliverable** | 63 / 3 |
| medium-2 | 347 (218) | 20/20 | delivered | 45 / 0 |

Chains (three parts each; the hidden score is against the whole brief).

| Chain | Part 1: min (paced), hidden, locked | Part 2: min (paced), hidden, locked | What ended it |
|---|---|---|---|
| medium-1, first | 281 (206), 12/17, 108/0 | 62, not scored | Part 2: the worker was killed for memory while the suite was written |
| medium-1, second | 190 (130), 7/17, 40/0 | 354 (254), 16/17, **82/0** | Part 2's release ran the shipped CI step, which runs the locked suite again; one page test timed out |
| medium-1, third | 258 (188), 6/17, 32/0 | 356 (184), 15/17, 43/4 | Part 2 stopped as "more than half undelivered": 4 failing tests touched 2 of its 3 criteria |
| medium-2, first | 419 (271), 10/20, 37/1 | never started | Part 1: one locked test wanted 401 from the sign-up route; a criterion the interface names may not be deferred |
| medium-2, second | 230 (160), 11/20, 48/0 | 138 (92), 19/20, **59/0** | Part 2's release ran `npm test`: a unit test of part 1 still expected one migration (reproduced: `tests/db.test.js:87`, with `002_orders.sql` beside it) |
| medium-2, third | 314 (147), 9/20, **47/0** | 170 (86), 17/20, **56/0** | Part 1: advisories on packages only the development file brings; continued by hand. Part 2: the release's unit-test step failed (6 failures, 24 errors) and no test round had run the unit tests |

Seven stops in six chains. Each part's own record gives the reason (`.harness/chained-parts.json`, field `why`): three
read "At release the stranger replay fails: the CI file's test command fails as written". The reviews list them as three
different causes (M2.13, M2.16, M2.37); they are one mechanism three times. Every seeded part had no project record
(`.harness/stack-pack.json` absent in all five part-2 workspaces, present in every part 1), which is why no earlier
stage measured or set aside those unit tests.

## 3. Findings, in order of what they cost

### Finding 1. A chain goes on only on a customer verdict: 6 of 7 stops, about 2,400 active minutes of parts that led nowhere

- **Evidence.** `server/runner.py:1961` settles a part as delivered when `stage == "complete" and not blocking`;
  `chained_parts.next_part` starts the next part only when every earlier one reads "delivered". "Blocking" is the list in
  `completion_verdict._BLOCKS`: about twenty kinds of release finding (a probe, the stranger replay, an advisory, and so
  on). Four stops had a fully green locked suite. The chains that stopped at part 2 had used 368 to 614 active minutes.
- **Root cause.** The question "can the next part be built on this?" is answered with "would we hand this to a
  customer?". Those are different questions. An advisory on a test package, a flaky second run of a page test, or a stale
  unit test says nothing about the interface the next part stands on. And the gate is passed once per part: whatever share
  of right products it refuses, a three-part chain meets it three times. On this version it refused 3 of 9 whole medium
  products that passed every hidden test, and 4 of 8 parts that reached release (small samples; the batch changes the rate).
- **What the batch does.** It removes each observed cause: the project record goes with a seeded product so unit tests
  are measured and set aside (LF.2486, LF.2490), the CI step that reruns the locked suite is recognised (LF.2516),
  development-only packages do not block (LF.2517), a criterion counts by its failing tests (LF.2491, LF.2492), the
  sign-up test goes back to its author (LF.2496). These are right and I expect each to hold for its case. None changes
  the rule, so the next kind of release finding ends the next chain.
- **Recommended change.** A part that is not the last goes on when (a) the product starts, (b) every locked test of a
  criterion its handed-on interface names passes, and (c) the earlier parts' tests still pass. Release findings of a
  middle part are written into the next part's brief, as `with_what_was_left_open` already does for open criteria, and
  are not a stop. The full release checks and the verdict apply to the last part, on the whole product. Applied to the
  seven stops: four go on at once, two more with the near-done switch, the seventh needs finding 2's retry.
- **How to tell it worked.** Chains reaching their last part: 0 of 6 now; at least 3 of 4 on each brief, untouched. The
  last part's hidden score equals whole (17/17, 20/20). No hidden test that passed after part N fails after part N+1.
- **What could go wrong.** A later part built on a part with a real fault outside the interface inherits it; the last
  part's release must then find it, with three parts of code behind it. Keep the carried list short and visible.

### Finding 2. Every part is a full run: the lead-in is paid three times and a failed part is final

- **Evidence (reproduced from transcripts).** Part-2 runs locked their suite 67, 85, 122 and 137 minutes after starting
  and wrote their first file at 83 to 169 minutes. Whole builds wrote their first file at 70 and 90 minutes (two runs
  read). So a part that adds a page or orders to a working service spends as long getting ready as a whole build does.
  Paced minutes through part 2, with part 3 still to come: medium-1 384 and 372 against 288 to 391 whole; medium-2 252
  and 233 against 202 to 409 whole. A chain therefore costs roughly 1.3 to 1.6 times a whole build at this size.
- **The small change-request briefs say the same.** They change about 500 lines of existing code and took 71, 80, 102,
  136, 174, 227, 240 and 304 active minutes (8 runs), median about 155, against a median of 98 for a small product built
  from nothing. Seven left a product with full marks, one of them in a run that failed because its suite never started the
  service; the eighth lost a test to a real fault (a delete that answers 204 with a body). Work on existing code is the harness's slower path, not its
  faster one, and a chain is made of it. Most of the extra time was the same missing record and suite start that the
  batch now gives (LF.2486 to LF.2489); I expect these briefs to come down toward the small median and that is the first
  thing to check.
- **The request does not get smaller either (reproduced).** The median request of a part-2 run was 72,000 to 85,000
  tokens; of a whole medium build 83,000 to 88,000; of a small change request 49,000 to 60,000. The project memory
  block is filled to its limit (about 140,000 to 150,000 characters) in part 1, part 2 and whole alike. The chain's
  promise of smaller working context is not met by cutting the brief; only the specification shrinks.
- **No second try.** `next_part` returns nothing once a part has a run that is not "delivered". A memory kill, a crash
  or one bad verdict ends the chain for good; the third medium-2 chain went on only because its plan file was edited by hand.
- **What the batch does.** `SEED_RUN` allows a hand-cut chain. The growth guard (LF.2545) should fail a stage and not
  the worker. Nothing tries a part again, and nothing makes a part lighter.
- **Recommended change.** (1) A part that ends not delivered is started once more from the previous part's commit, with
  the reason in its brief; a person can ask for it again (`loop.sh`). (2) A later part reuses what the chain already
  decided: the stack, the design decisions and the interface are given as settled, so intake, stack choice and the design
  reviews are asked only about what the part adds. Measure the lead-in; do not assume it.
- **How to tell.** Minutes from a later part's start to its first written file: 83 to 169 now; under 45. Paced minutes
  of a finished chain no more than 1.3 times the whole median on the same brief.
- **What could go wrong.** A second try doubles the cost of a part that fails for a real reason; one try only.

### Finding 3. `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART`: right idea, narrow reach, and it can carry a wrong test forward

- **What it does (read in `graph/undelivered.py`, `chained_parts.may_go_on` and `settle`).** A part stuck after its one
  re-plan, with at most a tenth of its locked tests failing, defers the failing interface criterion, is released, and the
  open criterion with its failing tests opens the next part's brief as work that part must do.
- **Reach.** Of the seven stops it would have acted on two: medium-2's first chain (37 of 38) and medium-1's third (43
  of 47). It does nothing for the four release stops, because `settle` looks at deferred criteria only when the release
  had no blocking gap.
- **The fault.** In both of those runs a failing test was wrong, not the product. Medium-2's one failing test demanded a
  token on the sign-up route, which the brief exempts. Of medium-1's four, one expected the page to send the test's own
  token (from the review; two others unsettled, one a real fault). The switch writes "does not hold yet in the product
  ... and is part of this part" with the failing tests named. So the next part is told to make a wrong test pass: it
  either bends a right product or spends its own attempts on it, and now with the interface at stake.
- **Recommended change before turning it on.** Carry a criterion forward only after its failing tests went through the
  dispute (the QA lead judged them against the brief), and word the carried item as "open: the test or the product",
  naming any test ruled wrong as not binding. Then measure it on. A tenth is a sensible limit for now.
- **Not settled.** Whether a part released this way reaches `settle` without a blocking gap ("The product is not ready
  to release" is one). The tests cover the escalation and `settle`, not a release between them. Watch the first run.

### Finding 4. After the first build pass, cost grows about with the square of size; this is what limits larger products

Medians, reproduced from the KPI records (146 completed small runs, 9 whole medium runs):

| | Small | Medium whole | Ratio |
|---|---|---|---|
| Criteria | 11 | 25 and 32 | 2.3 to 2.9 |
| Locked tests at the end | 17.5 | 57 (41 to 93) | 3.3 |
| Minutes to the end of the first build pass | 41 | 116 | 2.8 |
| Minutes after it | 48 | 268 | 5.6 |
| Model calls | 190 | 798 | 4.2 |
| Input tokens | 8.2 million | 56 million | 6.8 |
| Tokens in the median request | about 43,000 | about 84,000 | 1.9 |
| Suite runs | 22 | 72 | 3.3 |
| Defects raised / left open | 3 / 1 | 18 / 16 | 6 / 16 |
| Fixer visits | 6 | 33 | 5.5 |

- The first pass grows in step with the brief. Everything after it grows twice as fast: more tests, each run more often,
  each failure sent to a fixer whose request is twice as large. Nearly all the time is model calls (309 of 420 minutes
  and 659 of 731 in two runs read), so time is calls times request size.
- Wrong tests grow with the suite. Small runs had 1.06 locked tests ruled wrong a run (3.9 per 100 tests; 71 of 150 runs
  had at least one). Medium runs had 1 to 3 ruled wrong and then ended with 2 or 3 more still failing in four of nine
  runs; in the two the reviews opened, those were faults of the tests (a lookup that matches several elements, a test
  that passes alone and fails in the suite). A dispute is shown six tests at a time.
- Left-open defects go from 1 to 16. That is why three of four medium-2 products with 20/20 read "not deliverable".
- **What the batch does.** Much of it is aimed here: checks before the lock (bundle B), the dispute shows a declared
  test first and judges every line (LF.2472, LF.2473), repairs are kept, stale findings are dropped. It is the right
  target. It is not measured on a medium brief.
- **Recommended.** Judge the batch on the medium briefs by two figures: minutes after the first pass (268 median) and the
  share of full-marks products called "not deliverable" (3 of 9). If the first does not fall below about 150, the fixing
  loop, not the chain, is what stands between the harness and larger products.

### Finding 5. Scoring and memory (smaller)

- A part was scored as the whole product and recorded as a silent loss; one part was scored against another benchmark.
  Fixed for scoring in the batch (LF.2497, LF.2498). Check that the Measure totals exclude parts.
- Memory: one chain lost part 2 to a worker kill (a process grew from 0.6 to 3.2 GB in 8 s; cause unproven, from the
  filed entry M2.5, not reproduced). Mutation of a medium page product beside live runs emptied the host. Transcripts of
  medium runs are 45 to 75 MB. None of this was measured against size; it is a risk, not a finding.

## 4. What breaks first at twice the size (an extrapolation from two sizes; treat as a forecast)

1. **The whole build's time budget.** A red brief gets 480 paced minutes, or 120 for each sprint if that is more. The
   whole runs used 288 to 409 paced minutes for two sprints, about 145 to 205 a sprint. A brief of twice the size plans
   about four sprints and still gets 480. Even if cost only doubled it would need 580 to 820; by the table above it would
   need more than 1,000. The run would end on its budget with a partial delivery.
2. **The chain's limit of three parts.** Each part must fit the small-brief band (21 criteria), and `MOST_PARTS = 3`:
   63 criteria at most. Twice medium-1 is 64. One cut was already refused on this version for a part of 25 criteria.
3. **The serial gate.** With five or six parts and the present rule, a chain finishes only if every part passes release.
   At a refusal rate of one in ten for right parts, six parts finish about half the time; at one in three, one in eleven.
4. **The regression net across parts.** Setting aside a unit test that fails beside a green locked suite is right inside
   one run. Across parts it lets part N quietly set aside part 1's tests. By part 5 the only thing holding early
   behaviour is the copied locked suite, whose median mutation score is 0.6 on small briefs and lower on page products.
5. **The request size does not break.** It is held to a budget, so a larger product shows as more reads and more calls,
   not as an overflow. One whole run did send 98 requests over 140,000 tokens (most 163,957 of a 170,000 slot): a
   test-writing order that carried every other order's cases. The batch removes the repeats (M2.41); check it on a medium run.

## 5. What the chain must show to be worth it for larger products

In this order; each is a figure the existing records give.

1. **It finishes.** At least 3 of 4 untouched chains reach the last part on each medium brief.
2. **It is not worse.** The last part scores what whole scores, and no hidden test passed after one part fails after the next.
3. **A later part is cheap.** Start to first written file under 45 minutes; median request of a later part clearly below
   a whole build's (it is equal now); paced minutes of a later part no higher than the first part's.
4. **Cost per part stays flat.** Part 3's minutes and fixer visits are no more than part 1's. If they rise with the
   part number, a six-part chain has the same square-law cost as a whole build and chaining buys nothing.
5. **It wins where whole loses.** On a new brief of about 55 to 65 criteria, run whole twice and chained twice. Chaining
   is worth keeping for larger products if whole ends on its budget and the chain delivers. This is the only test that
   can confirm the owner's judgement; the medium briefs can only show the chain is no worse.

## 6. What to remove or stop

- Stop measuring chains against whole on the two medium briefs under the present go-on rule: six chains (about 2,800
  active minutes) produced one result, that the rule stops them.
- Stop reading a part's release verdict as the chain's permission to go on (finding 1).
- Do not add further pattern fixes for single release findings that stopped a chain; change the rule once.
- Do not turn `CHAIN_GOES_ON_FROM_A_NEARLY_DONE_PART` on until carried tests have been through the dispute (finding 3).
- Remove the fixed three-part limit; let the count follow the brief's measured size.
- Stop running mutation on medium page products while runs are live (from M2.5).

## 7. What I could not settle

- Whether the batch's fixes make a part pass release: nothing of the batch has run. Each fix has a test; none has a chain.
- Whether chaining helps at a larger size. No brief larger than medium-1 exists, and part 3 was never built, so nothing
  is known about a third part or about cost per part beyond the second.
- Why the time after the first pass grows with the square of size. I measured that it does, not the split between wrong
  tests, fixer request size and review rounds on a medium run.
- The two unsettled failing tests of medium-1's third chain, and whether the 2 or 3 tests failing at the end of each
  "not deliverable" medium-2 whole run were all test faults (two runs from the reviews; I did not run the tests).
- The cause of the memory growth, and how memory scales with product size.
- Two runs is a small sample for the lead-in times of whole builds, and the square-law forecast rests on two sizes.
- One note on my own work: to count disputed tests I briefly placed two small files in the worker container's `/tmp`
  and removed them; nothing in a workspace, record or run was touched.
