# Why quality is not improving: plateau review, 2026-12-22

Written for the owner. Read-only: nothing in `src/`, `tests/`, `scripts/`, `docs/`, the runs or the model server was
touched. Figures were computed for this review from `data/bench/run-*.json`, `data/bench/mutation/`,
`data/kpi/ledger.csv`, `reports/scorecard/2026-12-22.md`, the fix log, `docs/measuring.md` and `git log`. The detailed
window is the 365 scored local runs started 12-12 to 12-22, the only ones that carry `started_at` and `harness_sha`.
Limits are in section 9.

## 1. The answer in short

1. **Nothing that describes the product has moved, on any measure, for eight weeks.** Full hidden marks have been
   86-95% every week since 10-27. The locked suite's mutation score has been 0.63-0.66 in every block of 130 runs across
   the whole ledger (1,165 rows). Plain `delivered` has been 44-57% every day since 12-14.
2. **The hidden tests can no longer show an improvement.** About 6% of runs lose a real test. Halving that needs about
   750 runs per arm to see. The benchmark is a regression check now, not a measure of progress.
3. **The fixes are not aimed at quality.** Of the 122 fix rows LF.2190-2340, about 95 repair the harness's own verdict,
   scorer, records, parsers or operations. About 14 touch what decides product quality: suite strength, defect closure
   and keeping to the brief.
4. **Quality is lost in four places, and each is a design property, not a bug:** the suite is locked before the code
   exists and nothing may strengthen it; the specification, the suite and the code are written by the same model from
   the same specification, so they share its mistakes; reviews find real defects that are then not fixed (55% of
   raised defects are left open); the product's own unit tests are written and not run.
5. **The loop cannot tell whether a quality change works.** 365 runs were spread over 41 harness versions (median 4
   runs a version; 28% mixed). 91 of 100 optional switches are "not measured". The server does about 50 runs a day,
   which is enough for a real two-arm test every two days, if the version is held still.
6. **What would move it:** six changes in section 7, each tested as a randomised two-arm batch on one frozen version,
   judged on suite strength, defects closed and clean deliveries, not on hidden marks.

## 2. What "quality" is, and whether each measure moved

| Measure | Earlier | Now | Moved? |
|---|---|---|---|
| Full hidden marks, per week from 10-27 (scorecard) | 93, 86, 92, 87, 89, 91% | 94, 95, 93% | Flat, at its ceiling |
| Every hidden and quality test passes (365 runs) | - | 336 (92%) | Flat by day (85-100%) |
| Silent loss (a test lost, no note naming it) | 8% (week of 12-14) | 5% (week of 12-21) | Inside the noise |
| Not deliverable | 27% (week of 12-08) | 7%, then 2 of 80 | **Fell** (default-allow gate, LF.2264) |
| Plain `delivered` | 60% (week of 12-08) | 50% (183 of 365) | **Did not rise**: the holds became "known defects" and "cuts" |
| Clean delivery: plain `delivered` and every test passing | - | 172 of 365 (47%) | The honest headline; never tracked |
| Locked-suite mutation score (ledger, blocks of 130 runs) | 0.64, 0.63, 0.66, 0.64 | 0.64, 0.65, 0.66 | Flat for two months |
| The same with the product's unit tests | 0.80 | 0.81, 0.83, 0.82 | Flat |
| Defects left open per run (last three blocks) | 2.2 | 2.3, 3.1 | Worse |
| Median wall minutes (last three blocks) | 65 | 91, 114 | Worse (partly six runs at once, section 10) |
| Mean second-pass minutes (last three blocks) | 36 | 47, 79 | Worse: doubled (same caution) |
| Handoff score | 0.97 | 0.99 | At its ceiling |

Two findings follow.

- **The verdict tiers carry no information about the product.** Runs that lost a hidden or quality test: `delivered`
  11 of 183 (6%), with known defects 11 of 91 (12%), with cuts 3 of 58 (5%), not deliverable 4 of 31 (13%). 164 runs
  that passed every test did not get a plain `delivered`.
- **Suite strength does not predict a loss either.** Loss rate by mutation score: under 0.4, 14%; 0.4-0.6, 6.5%;
  0.6-0.8, 5%; over 0.8, 10.5%. A weak suite is a real fault of the product (nothing protects the next change), but
  the hidden tests do not see it.

The owner's impression is right. The hidden score says "95%, fine" while suite strength, open defects and time per
run say "no better, slightly worse".

## 3. Are the measures themselves sound?

Mostly, with three cautions.

- **Rig misses are scored as product failures.** 29 runs lost a test. About 7 of them are the rig not finding the
  product's shape, each still recorded as a loss and most as a "silent loss": openhours-lib scored 0/10 three times
  (`run-a19efb68`, `run-d2a19c9d`, `run-77ac4abf`, the last one the `src/` layout bug fixed today as LF.2335),
  expenses-api 0/10 (`run-a14abfca`, no totals address found), countdown-page (`run-efce9903`), openhours holidays
  (`run-6d5172b8`). The real product loss rate is therefore about 22 of 365 (6%), and the weekly "silent loss" count is
  inflated by about a third.
- **The mutation score is a mean of 12 changes a run.** Within one family its spread is 0.16. One run says little; 40
  runs an arm show a move of 0.10.
- **Records before 12-12 have no start time**, so 851 of 1,182 are dated by file time, which moves on a rescore. The
  weekly table before 12-12 is approximate.

The instrument still takes about one fix row in six (20 of 122; three today: LF.2335, LF.2336, LF.2339).

## 4. Where quality is actually lost

**4.1 The suite is written before the product and then locked; mutation findings may not touch it.**
`acceptance/mutation_guided.py` says it plainly: "The locked suite stays as it is; no stage may edit it." A surviving
change becomes a request for one more unit test. That is why the locked-suite score has not moved from 0.64 in 1,165
runs while `MUTATION_GUIDED_TESTS` was on in 489 of them ("no signal" in the register): the mechanism cannot move the
number it is named after. Browser suites are excluded altogether. About 650 release notes in this window say the suite missed a deliberate change, and nothing acts on them. Worst families: guestbook-app 0.37,
expenses-api 0.38, notes-api-hono 0.44, pantry-api 0.46.

**4.2 One model writes the specification, the suite and the code from the same specification, so a wrong reading of
the brief passes every internal check.** By the fix log's own diagnoses, about 15 of the 22 real losses are a rule of
the brief changed or dropped in the specification and then held by the locked suite: textkit-lib whitespace and empty
text (`run-943aa3f1`, `run-5d66327d`, `run-e4377cf5`, `run-c29bca7d`), hours-cli rounding (`run-9937ae17`,
`run-88cf15ad`), polls-api list wrapped in an invented key (three runs), wordstats-cli apostrophes (`run-afc98776`,
`run-ccc2b268`), pantry dates, web-todo empty title (two runs), splitbill rounding. The loop has answered each with a
new specification rule (LF.2205, 2220, 2230, 2253, 2257, 2290, 2296, 2298, 2305). The 12-16 review asked for the class
to be measured before a third rule was added; six more rules followed. The cause is structural: the only reader
independent of the specification is the hidden test, which the harness never sees.

**4.3 Reviews find real defects; the harness does not close them.** Over the window: 1,695 defects raised, 707 fixed
(42%), 934 left open (55%), 167 fixes reverted. Of about 5,300 fix-stage minutes, 762 (14%) ended in a fix. A review
finding or contract gap that makes a run "known defects" is present in 118 runs (32%). A sample of 26 shows most are
specific and true, and three kinds recur:
- "Work order N of the milestone was not performed" (hours-cli `run-6ae9b50a`, csvsum-cli `run-20a606a6`, openhours-lib
  `run-25040004`, fullstack-bookmarks-py `run-76da39a6`, notes-api-csharp `run-3c6d30fd`). The planned repair was never
  made and nothing checked that it was.
- A finding that is right and blocked by the lock: in both wordstats-cli losses the milestone review named the wrong
  word pattern and said the locked suite "encodes the same wrong word rule, so ... the blocking fix cannot pass as
  things stand". The product shipped with the defect, the finding recorded as minor in one run.
- A finding against something the specification invented (a "forbidden" `/health` route in roombook-api
  `run-0849cbed`; an "Error Catalogue wording" in hours-cli). The product is fine; the specification made up the rule.

**4.4 The product's own unit tests are written and not run.** A unit-test shortfall is present in 77 runs (21%) and
turns a product that passes everything into "with cuts". Today's research found the cause: tests are drafted and first
run only in a remediation round, after the product has moved away from them. LF.2338 repairs them late; the cause is
upstream.

**4.5 Notes bury the signal.** 13.1 gaps a run, 14-16 this week; 736 of 4,794 (15%) are design-review "the
specification says opposite things" items, a check earlier measured as false.

## 5. Is the improvement loop itself the limit?

Yes, in four ways.

- **Fixes go where the alarms are, not where quality is lost.** By keyword, first match (indicative): of 122 rows,
  55 are a right product held or mislabelled by the gate, 20 scorer, rig or records, 12 operations and engine, 8
  parsers of the model's prose, 13 other; 8 touch suite quality, 5 defect closure, 1 brief fidelity. Fix rows continue
  at 6-27 a day with no downward trend, so the harness is not converging by this route either.
- **Nothing is measured at a size that can show an effect.** 41 versions for 365 runs; only one version reached 50
  runs. Mixed runs were 70% on 12-19 and 93% on 12-20. "Two runs per family on and off" cannot detect anything in
  section 2: for the unit-test repair (LF.2338, target class 24 of 294 runs) a fall from 8% to 3% needs about 300 runs
  an arm. Sizes that are detectable at 80% power: mutation score +0.10, about 40 runs an arm; plain `delivered` 50% to
  70%, about 95 an arm; open defects down by 1.5 a run, about 55 an arm.
- **The harness keeps growing at a flat score.** `src/` is 253,000 lines of Python (249,000 on 12-12; the agreed target
  was under 180,000). Optional switches went from 94 to 102; 91 of the 100 in the register are "not measured".
- **The benchmark is at its ceiling.** 39 families, 8-10 hidden tests each, 30 of them at 100% full marks over the
  window. It can show a regression; it cannot show an improvement.

**Model or harness?** At this brief size the model's first build passes 92% of everything, so the model is adequate
for the building. The weak points (4.1 to 4.4) are in how the harness uses it. Whether a stronger model on the review
and judgement stages would close more findings is still unmeasured: the 12-12 review's arm for it was never run, and
hosted runs are the owner's to start.

## 6. Earlier reviews: what was built, and did the number move?

| Recommendation | Built / on? | Target measure |
|---|---|---|
| Default-allow gate (12-12 C1, 12-16 C1) | Built, on (LF.2203, 2263, 2264); gaps are still free text matched by patterns | Not deliverable 27% to 2-7%: **moved**. Plain `delivered` 60% to 50%: **did not** |
| Gate replay, scorecard, dated records, failed starts recorded, failure classes, precision per check | Built, in use | Tools; this review used them |
| No fix on one run; no deploys into live runs (12-12 S2, S3) | **Not held** | Median 4 runs a version (target 36); 28% mixed (target 0) |
| One frozen batch a week (C3) | Once (50 runs), not repeated | - |
| No new switches; remove the unmeasured (S4) | **Not done** | 94 to 102; 91 unmeasured |
| Two-week deletion period (T3) | **Not done** | 249,000 to 253,000 lines |
| A third of capacity on medium briefs and change requests (C5) | **Not done** | 7 change-request runs of 365; one hosted medium run, failed |
| Rigs fail as "rig could not find" (C6) | Half: the message exists, the run still scores 0 as a silent loss | About 7 such runs |
| Smaller pipeline arm (C7); stronger model on judgement stages (C8, owner's) | Not run | Unmeasured |
| Measure specification invention before another rule (12-16 C6) | **Not followed**: six more rules | Class rate unknown |

What repaired the verdict and the records was built and worked. What changed how the loop runs was not held. Nothing
in either review aimed at suite strength or defect closure, which is why those did not move.

## 7. Ranked plan

Each change is general: no language, framework, product or engine is named. Each is tested the same way: one frozen
version, each new run assigned on or off in turn across all families, hidden and quality scores required not to fall.
At 50 runs a day an 80-run test takes under two days.

| # | Change | Measure it should move | Proof | Risk |
|---|---|---|---|---|
| 1 | **Hold the version and randomise.** One frozen version a week; quality changes ship only as an on/off arm; fixes to the gate, scorer and records wait for the boundary. Track "clean delivery" (47%), mutation score, defects closed and second-pass minutes as the headline, not hidden marks | Runs per version 4 to 80 or more; mixed runs to 0 | It is the method; no arm | Bugs wait up to a week; accept all but a crash |
| 2 | **Strengthen the suite once, after the first green build and before the final lock.** Run the deliberate-change probe on the locked suite; its author may only add tests; each added test must pass on the product, fail on the change, and quote the sentence of the brief or interface it holds. Include browser suites | Locked-suite mutation score 0.65 to 0.80 | 40 runs an arm | Added tests pin an invented rule: refuse any test that quotes no brief or interface line |
| 3 | **A reader of the brief that never sees the specification.** A separate stage, shown only the brief, writes a short set of black-box examples the brief states outright; they run against the built product at release. A disagreement with the locked suite is ruled for the brief and reopens the locked test | Real losses 6% to 3%; silent losses | First offline, no full runs: on the 22 stored losing products and 50 clean ones, count caught and false alarms. Ship only if it catches 8 or more with at most 3 false alarms | It shares the model's blind spots; the offline replay says so in a day |
| 4 | **A finding closes on a check, and a work order on a proof.** A gating review finding must come with a check that fails now (a command, a request, a test); the fixer is done when it passes; a finding given no failing check in one try becomes a note. Before a milestone review, the harness verifies each work order's stated change is present | Defects fixed 42% to 60%; "known defects" runs 32% to 15%; second-pass minutes 79 to 50 | 55 runs an arm | Reviewers write checks that pin invented rules; same guard as item 2 |
| 5 | **Run the product's unit tests when they are written, and again after each product rewrite.** A file that does not build or load goes straight back to its writer. LF.2338 stays as the late net | Unit-test shortfall 21% of runs to under 8%; escalations on unit tests alone 8% to under 3% | 95 runs an arm, or pool with item 4's batch as a second factor | Extra minutes early; expected to be repaid in second pass |
| 6 | **A benchmark that starts below 90%.** Score rig misses as `rig_miss`, not as a loss. Add a capability set: change requests on stored products for every family (7 runs today), two medium briefs with rigs, and for each family 5-10 added hidden tests on rules the brief states in one sentence. Keep today's set as the regression check | A measure with room to rise | The first batch sets the baseline | Rig work, about a week; without it items 2-5 are judged only on internal measures |

Order: 1 now; 3's offline replay and 6's rig-miss class this week (no runs needed); then 2, 4 and 5 as arms.

## 8. What to remove or simplify

- The design review's "specification says opposite things" items in delivery notes (736 gaps, measured false).
- The 91 unmeasured switches, by rule in one commit: on by default becomes built in; off by default with no arm queued
  in section 7 is deleted with its code.
- Mutation findings as unit-test requests (`MUTATION_GUIDED_TESTS` as built): replaced by item 2.
- Further specification rules for single invented-limit cases: item 3 replaces the series.
- The mix of verdict tiers as a progress figure, until item 4 makes "known defect" mean a checked, unclosed defect.
- Per-run product reviews for runs with nothing new: a generated line is enough.

## 9. What other harnesses do differently

- **The evaluator is separate from the builder and drives the running product**, because a model judges its own work
  too kindly ([Anthropic, harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps)). Item 3.
- **A generated test is kept only if it fails on a deliberate fault and passes without it**; engineers accepted 73% of
  such tests at Meta ([arXiv 2501.12862](https://arxiv.org/abs/2501.12862)). The harness has the probe and discards its
  result at the lock. Item 2.
- **Properties from the stated behaviour, not examples from the implementation**
  ([agentic property-based testing, arXiv 2510.09907](https://arxiv.org/abs/2510.09907)). Suits item 3 for libraries
  and command-line tools.
- **A saturated evaluation becomes a regression suite, and a new one is built that starts low**
  ([Anthropic, demystifying evals for AI agents](https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents)). Item 6.

## 10. What I did not verify

- Causes of the 22 real losses come from the fix log's diagnoses and the failing tests' messages; I opened one run in
  full (`run-ccc2b268`, with `loop.sh defects` and `audit`).
- The fix-row classes are by keyword and could be off by ten either way.
- Ledger blocks are in file order, close to but not exactly time order.
- 3,283 fix minutes have no recorded outcome and are in the denominator of the 14%; the 42% of defects fixed does not
  depend on them.
- Sample sizes are simple two-arm estimates at 80% power from the spreads measured here.
- The rise in minutes per run coincides with the engine change of 12-18 and six runs at once from 12-19, so it is not
  all the harness's doing; the rise in open defects does not depend on either.
- Whether a stronger model changes any of this was not tested.
