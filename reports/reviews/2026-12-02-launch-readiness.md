# Launch readiness review (2026-12-02)

Read-only review, one of four parts of the deep review of 12-02. Nothing was run, deployed, edited or committed.
Times are JST. Evidence: `docs/STATE.md`, `docs/PRODUCT.md`, `docs/improvement-plan.md`, `docs/owner-decisions.md`,
`reports/audits/2026-11-30-measure-batch.md`, `reports/audits/2026-11-24-why-medium-briefs-fail.md`,
`reports/audits/2026-11-29-deep-review.md`, `reports/audits/2026-11-30-reading-limits-review.md`, the five
medium-run reviews in `reports/product-reviews/`, `docs/archive/reviews/launch-review-2026-11-16.md`,
`data/kpi/ledger.csv` (622 scored runs) and `git log`. "Unverified" marks what I could not settle from files.

## 1. Executive summary

**Verdict: launchable for small briefs on the supported stacks, with first invited users on Thursday 12-10 at the
earliest and Tuesday 12-15 if one fix round is needed. Not launchable for medium or large briefs, and no date for
them can be defended yet.**

"Launch" is already defined by the owner (decision 5 of 11-18): a private, self-hosted, single-tenant beta for 5-10
invited users, on Python and JavaScript small products, with the time budget stated. I keep that definition and
measure against it.

What the data say:

| Question | Answer | Evidence |
|---|---|---|
| Do small briefs deliver? | Yes, on the briefs the harness was tuned on | Measure batch: 26 of 28 runs passed every hidden test (95% interval 77-98%); supported stacks only: 15 of 16. Six of six scored runs after the fix batch passed every hidden test |
| Is "delivered" honest? | Nearly. No delivered product failed a hidden test in the 34 newest scored runs; 3 lost a brief edge without the verdict saying so | batch verdicts 24 right, 3 partly, 1 wrong; the last silent hidden loss was web-todo 8 on 11-29 |
| Does it work on a brief it was never tuned on? | **Not known.** The held-out family `shortlinks-api` has no scored run in the ledger or `data/bench`; every benchmark brief has an Interface section, which a user's brief will not | section 3, criterion 3 |
| Do medium briefs deliver? | **No: 0 of 5 since 11-22** (0 of 7 counting the two killed on 11-15). 8.5 hours to 2+ days each, best result 9 of 13 criteria | section 4 |
| Is the build that was measured the build that would ship? | No. 49 fixes (LF.1864-1912) went in after the frozen batch; about 1,000 fixes in the 16 days since the launch review | `git log`, fix log |
| Can a stranger install it? | Probably; never tried. A README quick start exists; no clean-machine trial is on record; there is no licence file; the operator password is in tracked `docs/HANDOVER.md` | section 3, criteria 7 and 8 |

The shortest path, in five steps (section 5 has dates, effort and risks):

1. **Today:** start the held-out runs that cost nothing to start (`shortlinks-api` twice, the low brief twice) as
   learning runs. This is the largest unknown that one day can close.
2. **12-02 to 12-04, in parallel:** build three launch blockers - a size notice and a run budget for briefs outside the
   supported envelope, three new held-out small briefs with hidden tests, and a clean-machine install trial.
3. **12-04 evening:** freeze one commit as the release candidate. No fix goes into it.
4. **12-05 to 12-07:** one release-candidate batch of about 52 runs on that commit, with the audit agent observing
   only. It is judged on the nine criteria of section 2.
5. **12-08:** decide. Met: tag, package, invite the first two users on 12-10. Missed: one fix bundle, re-run the
   failed families, launch 12-15.

Where I disagree with the existing plan:

- **The plan has no launch path in it.** `docs/improvement-plan.md` is 216 lines of features and measurements; the
  release-candidate count is parked and nothing names what must be true to ship. Sections 3.0 to 3.6 should all
  stop until the release candidate is tagged, except the three blockers above.
- **Medium briefs must leave the launch's critical path.** Five attempts in ten days produced several hundred fixes
  and no delivery. Each attempt was in thorough delivery (the least-used path: 4 of the last 150 runs when first
  measured), most had deploys into them, and none is scored. The evidence does not show convergence; the same
  cause (a rate limit the product has against a suite that signs in from one address) ended both the first run
  (11-22) and the fifth (12-01). Medium needs a scored benchmark and two cheap experiments before more runs
  (section 4.3).
- **The switch off-arms should not be run before launch.** About 90 switches wait for off runs. The batch measured
  one configuration; ship that configuration and measure arms afterwards.
- **A two-per-family batch does not make a release candidate.** The owner's rule of 11-30 says "if all deliver
  correctly, small briefs are a release candidate". Two did not, and 28 runs bound the loss rate only below
  about 23%. The batch in step 4 fixes both.

The honest one-line position for the owner: small briefs are about one week of disciplined freezing and measuring
away from a beta; medium briefs are a research problem with no date, and saying so at intake is what makes the small
launch safe.

---

## 2. What "launch ready" means: nine criteria

Scope: the beta of owner decision 5. Each criterion has a number that a frozen batch or a trial can produce. "RC
batch" is the release-candidate batch of section 5.

| # | Criterion | Target for launch | How it is measured |
|---|---|---|---|
| 1 | Correctness on small briefs, supported stacks | at least 90% of runs pass every hidden test, on one frozen commit, at least 4 runs per family, at least 40 runs; no family below 3 of 4 | `loop.sh score`, `data/kpi/ledger.csv` (`hidden_score`) |
| 2 | Verdict honesty | zero silent hidden losses (verdict "delivered", a hidden test fails) in the RC batch; silent edge losses at most 1 in 20 runs; at least 85% of right products plainly "delivered" | `silent_loss` and `verdict` in the score; the batch report's "verdict right?" column |
| 3 | Generalisation | on briefs never tuned against: at least 80% pass every hidden test, zero silent hidden losses, at least 12 runs over at least 4 briefs, 3 of them without an Interface section | held-out families; same scorer |
| 4 | Time and cost per run | median at most 90 active minutes, 90th percentile at most 4 hours, no small run past 6 hours; the README states it. Hosted cost stays under the 8 USD per-run ceiling when a hosted model is used | `active_minutes`; `MAX_RUN_COST` ceiling |
| 5 | Unattended reliability | at least 95% of started runs reach a verdict with no operator action; zero runs end by a harness crash; every stop names its cause on the run page | interventions logged per run in the RC batch (new: section 5, item B3) |
| 6 | Honest scope: briefs outside the envelope | a brief past the supported size is told so before it starts; every run stops inside a stated budget with a verdict and whatever was accepted downloadable; 3 of 3 medium-brief trials do this | intake notice; run budget; the medium brief run three times |
| 7 | Security and isolation for a single-tenant install | no credential in tracked files; fresh secrets per install; command execution opt-in; the measured sandbox mode is the documented one; known gaps stated in the README | file check; `scripts/setup-env.sh`; README |
| 8 | Install and onboarding | a person who is not the owner goes from clone to a delivered product in half a day using the README only; 2 of 2 trials; a licence file exists | clean-machine trial, timed, every stumble filed |
| 9 | Data safety and support | nightly backup with a restore check; disk guard; an upgrade between two tagged versions keeps runs; a failed run gives the user a cause, an action and a file to send; a known-limits page | `loop.sh backup --check`; upgrade trial; failure cards |

Not criteria for this launch, on purpose: multi-tenant isolation, a network-level egress filter, non-Python/JS
stacks (experimental, labelled), medium and large briefs (labelled, stopped honestly), hosted-model tuning,
brownfield changes (`tasks-api-change` has 2 scored runs, both from 11-04).

---

## 3. Where each criterion stands

### Criterion 1: correctness on small briefs. Close; needs a frozen confirming batch.

- Measure batch, frozen at `18602eb`, 28 runs: 26 passed every hidden test (93%; 95% interval 77-98%).
- Supported stacks only (web-todo-react, notes-api, notes-api-hono, notes-api-js, wordstats-cli, textkit-lib,
  fullstack-bookmarks, tasks-api; 16 runs): 15 passed every hidden test. The one loss was on the most basic supported
  family, notes-api in Python (4 of 9; one SQLite connection used across threads).
- After the fix batch: re-runs notes-api 9/9, textkit-lib 8/8, notes-api-java 9/9; learning runs ruby 9/9, rust 9/9,
  tasks-api 10/10. Six of six.
- Longer view from the ledger (runs scoring full hidden marks, all models): week of 11-03 122 of 141, 11-10 122 of
  132, 11-17 111 of 127, 11-24 63 of 71, 12-01 and 12-02 31 of 32. Steady at 87-97% for a month; the trend is flat
  to slightly up, not a step change.
- **Gap:** two runs a family cannot tell 93% from 80%. `web-todo` (plain JavaScript, supported) was not in the batch
  and its last run (11-29) lost a hidden test silently. `fullstack-bookmarks-py` was not in the batch either.
- **Gap:** the deployed code (`742c21e`) is 49 fixes past the measured code. The first learning run on it failed at
  34 minutes on a new false message (LF.1912). The post-fix evidence is 6 scored runs.
- Distance: one frozen batch of about 40 runs. Likely to pass on current numbers.

### Criterion 2: verdict honesty. Close on hidden tests; a known hole on edges.

- Batch: verdicts right 24, partly 3, wrong 1. No silent hidden loss in 28 runs: both hidden failures were called
  ("not deliverable", "run failed"). Zero in 28 bounds the true rate below about 10%.
- Silent hidden losses on Qwen since 11-24: three in about 99 runs (wordstats-cli twice, "The 3", fixed as LF.1317;
  web-todo 8 on 11-29, fixed as LF.1690). None in the 34 scored runs since.
- Silent edge losses: textkit-lib round 1 (6/7, "delivered"), the Java re-run (7/8, malformed JSON answered as a
  server error), fullstack-bookmarks on 11-30 (quality 0.71). Three in about 37 runs, about 8%, above the 5% target.
  The batch report files this ("a failed edge that no verdict names") and nothing is built for it. `EDGE_PROBE` is
  listed in the plan as "on; never fired".
- The other direction: of the 15 supported-stack runs with a right product, 13 were plainly "delivered" (87%). In
  the 42 runs to 11-28 it was 29 of 38 (76%), so this has improved.
- Weak suites behind right verdicts: mutation score under 0.5 in 8 of 25 batch runs (tasks-api 0.33, hono 0.25,
  web-todo-react 0.25). The verdict was right each time, but these are the runs where a wrong product would pass.
- Distance: met on hidden tests if the RC batch repeats it. On edges, either build the filed fix (a release probe
  result that fails is named in the verdict) or accept 8% and say so in the known limits. I recommend building
  it: it is the one honesty gap with three recent cases.

### Criterion 3: generalisation. Unmeasured. The largest gap.

- Every number above comes from 14 families the harness has been fixed against for about 620 scored runs and about
  1,900 logged fixes. The fixes are written to be general, and tests enforce the wording, but nothing has measured
  whether they are.
- `benchmarks/shortlinks-api` exists with hidden tests, a quality set and a reference, and `docs/PRODUCT.md` 14.2
  calls it "held out from tuning". I found no scored run of it in `data/kpi/ledger.csv` or `data/bench`.
  `notes-api-stale-knowledge` has none either.
- All 20 benchmark briefs have an Interface section that names routes, labels and the start command. A beta user's
  brief will usually have none. The launch review of 11-16 found that 1 of 19 non-benchmark runs had ever
  completed, and asked for held-out briefs without an Interface section (LR.41). I found no sign LR.41 was built
  (it appears in neither the fix log nor the archived plan's built rows).
- The low brief (`tests/brief_low.md`, 26 lines) has no result on record since the launch review. The owner's
  paused `run-038f45bb` is a low-brief run still waiting.
- Distance: unknown. Cheap to find out: `shortlinks-api` and the low brief can start today; three new briefs take
  about two days to write with their hidden tests. If the held-out rate comes in under 80%, the launch moves by
  the time one fix round takes, and it is far better to learn that on 12-03 than from the first invited user.

### Criterion 4: time and cost. Met for small briefs.

- Batch (26 scored runs): median 68 active minutes, 90th percentile 181, longest 217, shortest 13. Supported
  stacks: median 64; two of 16 runs passed 3 hours (web-todo-react 213, tasks-api 217). The README's "one to three
  hours" is nearly true; "up to four hours for a product with accounts" would be true.
- Spread inside a family is large (web-todo-react 64 and 213; wordstats-cli 29 and 83). Time follows the number of
  sprint re-plans: 8 batch runs had 3 or more lead plans.
- Tokens per run: median 3.9 million in and 0.38 million out, most 24 million in. On the owner's hardware the cost
  is electricity and time. Hosted cost on today's harness is unmeasured: the approved Haiku test (owner decision 4
  of 11-18) still waits on the key. The 8 USD ceiling exists (LF.1107).
- Distance: none for small briefs. Change one README sentence.

### Criterion 5: unattended reliability. Probably near; never measured honestly.

- Batch: 27 of 28 runs reached a verdict; one ended "run failed" (Java 2, the service never started, with a harness
  fault in it, LF.1893). After the fix batch, 1 of 4 learning runs failed at 34 minutes on a harness fault.
- Every run so far has been watched by an audit agent every 15 minutes that resumes, rewinds, approves review
  gates, restarts Docker and clears the disk. The batch report records a web-todo run that "recovered" and review
  gates answered by the agent. How many batch runs needed any of that was not counted. A beta user has no such
  agent.
- Past harness crashes were real and varied: a model outage (LF.1438), an image sent to a model without vision
  (LF.1495), one undecodable byte (LF.1498), host memory, a full disk. All fixed; the class is "the next one".
- Distance: one batch with interventions counted. Target 0 interventions in at least 95% of runs.

### Criterion 6: honest scope for larger briefs. Not met. A blocker, and small to build.

- `support_matrix.for_the_brief` warns on language and model tier only. The medium brief names Python or Node
  with React, so it gets no notice. A user who pastes it today waits two days for "failed".
- A sprint has a time budget (126 minutes for the medium sprints) but the run of 12-01 spent 257 active minutes in
  sprint 3 "twice over" and the whole run lasted from 11-29 to 12-01. There is no stated whole-run budget a user
  can see before starting.
- When the 12-01 run failed it had two accepted sprints (35 of 41 tests at the end of sprint 2). Whether the user
  can take that product with a plain statement of what works is unverified; the review does not say.
- Distance: 2 days of building (section 5, B1), then three medium-brief trials that only need to stop honestly.

### Criterion 7: security and isolation, single-tenant. Mostly met; two owner actions open.

- In place (per `docs/PRODUCT.md` 15 and the launch-review fix rows LF.914-LF.965): fresh secrets per install,
  command execution off until allowed, secrets encrypted and write-only, viewer role narrowed, hardened git on
  uploads, container mode with per-pack images, untrusted text defanged, web reads to public addresses only.
- Open: the operator password is still in tracked `docs/HANDOVER.md` section 2 (owner decision 6 of 11-18, "before
  the first outside user"). It is also in git history, so rotating matters more than moving it.
- Open: no licence file at the repository root.
- Unverified: which sandbox mode the Measure batch ran in. The README recommends `container`; the handover treats
  container mode as an overlay to add. If the batch ran `in-container`, the shipped default has less run evidence
  than the numbers suggest. One line in the RC batch report settles it.
- Accepted for this launch and to be stated in the README: no network-level egress filter; the worker holds
  Docker access through a proxy, the validating broker is built and not wired; tenant isolation is not a claim.
- Distance: one hour of owner action, one README paragraph, one check.

### Criterion 8: install and onboarding. Built; never tried by an outsider.

- `README.md` (90 lines) has a quick start, model connection with a diagnose step, command permission, first run,
  the three verdicts, download. The launch review's Phase 3 items (LR.30a to LR.38) have fix rows.
- No record of a clean-machine install: no report, no audit, no fix row. Everything was built and tested on the
  owner's host, with the owner's model servers (olla over two llama.cpp instances, 93K context a slot). A beta user
  will more likely run one LM Studio or llama.cpp server with a different window and one slot.
- Distance: half a day for a trial on a scratch clone and compose project, plus up to a day of fixes. A second
  trial by the owner or the first invited user on another machine is the real test.

### Criterion 9: data safety and support. Mostly met.

- In place: nightly `pg_dump` with a restore check and an external copy, a disk guard in the readiness check,
  retention at 60 days, notices for failed and stuck runs (LF.948), failure cards (LF.939), resume, rewind, clone.
- Not on record: an upgrade from one tagged version to the next that keeps existing runs resumable (there has never
  been a tag); a known-limits page for users; one file a user can send when a run fails (the run doctor exists in
  the UI; whether it exports is unverified).
- Distance: about one day (tag, upgrade trial, a known-limits page drawn from `docs/PRODUCT.md` 17).

### Scoreboard

| # | Criterion | Status today | Blocks launch? |
|---|---|---|---|
| 1 | Small-brief correctness | 93% on a superseded commit, 2 a family | yes, until the RC batch |
| 2 | Verdict honesty | hidden: met in 34 runs; edges: 8% silent | yes for hidden; edge fix strongly advised |
| 3 | Generalisation | no data | yes |
| 4 | Time and cost | met | no |
| 5 | Unattended reliability | about 93-96%, interventions uncounted | yes, until counted |
| 6 | Honest scope | not built | yes |
| 7 | Security, single-tenant | two owner actions, one check | yes (small) |
| 8 | Install | untried | yes |
| 9 | Data safety, support | one day short | partly |

---

## 4. Medium and large briefs

### 4.1 What the data say

Every run of the owner's medium brief (`tests/brief_medium.md`: a task dashboard with accounts, teams, React,
PostgreSQL, migrations, Docker; 32 lines):

| Run | Dates | Length | Mode | Ended | Got to | Main cause recorded |
|---|---|---|---|---|---|---|
| two runs | 11-15 | 12 h each | unverified | killed by the job limit | 1 sprint of 3-4 | time limit (fixed, LR.2) |
| run-8f0be29e | 11-22 to 11-24 | 24 h 15 min | thorough | failed, sprint 2 | 17 of 97 tests | the spec's rate limit against the suite; fixes judged by count; 63% of calls only read |
| run-c53e7bd2 | 11-24 to 11-25 | 10 h | thorough, about 12 deploys | failed, sprint 2 | sprint 1 of 3 (18 of 18) | reading loops; build handed over unfinished; sprint time budget |
| run-bc3cbd00 | 11-25 | 8 h 34 min | thorough, frozen | failed, sprint 3 | 9 of 13 criteria, quality 31 of 100 | the suite author returned no answer |
| run-32362f3b | 11-25 | about 12 h | thorough | failed, sprint 1 | 9 of 21 tests | fixers never shown the error |
| run-9e390449 | 11-29 to 12-01 | 2+ days | thorough, fixes deployed in | failed, sprint 3 | 4 of 17 criteria, 36 of 73 tests | the product's login limit spent by the suite; a lead looping on a request twice its room |

Six readings, in order of how sure I am:

1. **It does not deliver, and it is not converging.** The best result was the third run. The fifth, after about
   500 more fixes, ended lower. Criteria grew from 13 to 17 because the harness now reads interface, migrations and
   Docker out of the brief (PQ.1): the brief got harder as the harness got more honest about it, which is right,
   but it means the later runs are not comparable to the earlier ones.
2. **The same cause came back.** A limit in the product against a suite that calls from one address ended run 1
   and run 5, with LF.1269 and LF.1275 between them. The fix bundle in the 12-01 review asks for it a third time.
   This is a design gap (nothing owns "limits the test server must lift"), not a bug.
3. **The window is too small for the work.** The 12-01 lead's request was 168,846 characters against a target of
   77,271; after each summary it held about 19,000 characters and read the same files again. The reading-limits
   review measured refusals at 7.5% of model minutes in that run against 3.5% on small runs. The plan itself
   records "0 summaries on 182K, one every 3-16 calls on 93K" (PF.1, waiting on the owner since 11-26).
4. **The evidence is confounded three ways.** All five runs since 11-22 used thorough delivery, which holds at
   gates for a person and was 4 of the last 150 runs when first measured. Four of five had deploys into them. None
   has hidden tests, so there is no score, only "failed".
5. **The product is usually closer than the verdict.** On run 1, lifting the limiter and three one-to-five-line
   fixes took a copy from 17 to 82 of 97 tests. The model can write most of this product; the harness cannot yet
   steer it there within a window of this size.
6. **Each attempt costs 8 hours to 2 days of one of two run slots.** Five attempts took about 4.5 days of slot
   time, a fifth of all capacity over the period, for no delivery.

Large briefs (`tests/brief_high.md`, 57 lines): no run on record since 11-15. Nothing can be said except that a
harness that fails the medium brief will fail this one.

### 4.2 A defensible launch scope

**Stage 1 (this launch): small briefs, supported stacks, with larger briefs refused honestly.**

- Supported: a single service, program, library or page, or a page with its own service, in Python or
  JavaScript/TypeScript; with accounts is in scope (tasks-api: 3 of 3 scored runs since the freeze at full
  marks, 130-217 minutes; a fourth failed at 34 minutes on a harness fault since fixed).
- Envelope, stated at intake from the criteria preview that already exists: up to about 12 criteria and one
  sprint plan of at most three sprints. The largest thing with evidence is tasks-api. The exact number should come
  from the ledger (criteria count against outcome), not from me.
- Outside the envelope: the start form says "larger than what this version delivers reliably; it will be tried
  for at most N hours and you will get what was proven", and the run carries that budget. This is the "not
  deliverable, here is what works" verdict the owner already has, applied on a clock.
- Experimental, labelled as today: Go, C#, PHP, Ruby, Java, Rust. The batch says they are better than their label
  (full hidden marks since the freeze: Go, C# and PHP 2 of 2 each, Ruby and Rust 3 of 3, Java 2 of 3). I would
  still not promise them at launch: each has 2-3 recent runs, and promoting them adds 24 runs to the RC batch. Promote after launch
  from beta and sweep data.
- Thorough delivery: labelled experimental. It waits for a person at design and suite gates whatever the review
  setting, it is where every medium failure happened, and it has almost no small-brief evidence.

**Stage 2 (after launch, no date yet): medium briefs.** Entry condition, not a date: two consecutive scored runs
of a medium benchmark at 70% or more of hidden tests inside 8 hours, on a frozen commit.

**Stage 3: large briefs.** Not planned until stage 2 holds.

### 4.3 The shortest path to medium (parallel to the launch, never on its critical path)

In this order, because each step is cheap and decides whether the next is worth doing:

1. **A scored medium benchmark** (about 3 days, no `src/` changes, can be built in a worktree now): the medium
   brief with an Interface section, a reference product, 25-30 hidden tests, a quality set. The 11-24 review asked
   for this; it is still not built. Without it every medium run ends in an argument about a word.
2. **One run in fast delivery, frozen, on four 93K slots** (about 10 hours). Separates "thorough mode" from "medium
   size".
3. **One run on two 182K slots, one run at a time** (owner changes the server setting, PF.1; about 10 hours).
   Separates "window" from "size". If the window is the cause this is the whole answer for stage 2, at the price
   of one medium run at a time.
4. **One hybrid run with the hosted judgement model** (the approved Haiku test; owner enters the key; under the
   8 USD ceiling). Separates "the local model cannot plan and judge at this size" from "the harness starves it".
5. Only then pick the fix list: the rate-limit ownership rule, the stage that cannot fit its request, the suite
   sharing state across sprint files (the three items of the 12-01 review).

Steps 2 to 4 are three runs and one build. They would have been worth more than the last three medium runs
together. Until they are done I advise against a sixth run of the same brief in the same mode.

---

## 5. Critical path to launch

Assumes two run slots, about one finished small run an hour across both (the batch: 28 runs in 29.7 hours), and
builders working in parallel worktrees as the owner approved on 11-20.

### 5.1 Work items

| Id | Item | Blocker? | Effort | Depends on | Can run beside |
|---|---|---|---|---|---|
| A1 | Start `shortlinks-api` x2 and the low brief x2 as learning runs today | yes (criterion 3, first reading) | 0 build, about 6 run-hours | nothing | everything |
| A2 | Owner: rotate the operator login and take it out of `docs/HANDOVER.md`; choose a licence; say whether stage 1 scope is accepted | yes (criterion 7) | 1 hour of the owner | nothing | everything |
| B1 | Envelope notice and run budget: the start form and `support_matrix` say when a brief is past the supported size; such a run has a whole-run budget; at the budget it ends "not deliverable" with accepted sprints downloadable and listed | yes (criterion 6) | 2 days | A2's scope answer | B2-B5 |
| B2 | Three held-out small briefs with hidden tests, quality sets and references, written by an agent that has not read the fix log; none has an Interface section; one Python service, one JavaScript page, one CLI or library | yes (criterion 3) | 2 days, no `src/` change | nothing | B1, B3-B5 |
| B3 | Interventions counted: every resume, rewind, gate answer, restart or deploy by the operator account or the loop is one record on the run; the batch report prints the count | yes (criterion 5) | 0.5 day | nothing | all |
| B4 | A failed release probe or edge is named in the verdict (the filed "failed edge that no verdict names") | strongly advised (criterion 2) | 1 day | nothing | all but B1 if they share `completion_verdict.py` |
| B5 | Clean-machine install trial: fresh clone, fresh compose project, one model server with one slot; time it; fix what stops it; README sentence on run time; known-limits page; licence file | yes (criteria 8, 9) | 0.5 day trial + up to 1 day fixes | A2 (licence) | all |
| C1 | Freeze: both suites green, tag the commit as the release candidate, deploy at a run boundary | yes | 0.5 day | B1-B5 merged | - |
| C2 | RC batch on the tag, audit agent observing only (it files, it does not act, except for a dead host) | yes (criteria 1-5) | about 55 run-hours, 2.5 days | C1 | D1, medium benchmark build |
| C3 | Score, report with intervals, decide | yes | 0.5 day | C2 | - |
| D1 | Upgrade trial between two tags; three medium-brief trials for criterion 6 (they need only stop honestly) | partly | 1 day, about 20 run-hours for the three trials | C1 | C2 on the second slot, or after it |
| E1 | Package: release notes, supported matrix, known limits, a feedback path; invite two users | yes | 1 day | C3 | - |

The RC batch (C2), 52 runs:

| Group | Families | Runs each | Runs |
|---|---|---|---|
| Supported, tuned | web-todo, web-todo-react, notes-api, notes-api-js, notes-api-hono, wordstats-cli, textkit-lib, fullstack-bookmarks, fullstack-bookmarks-py, tasks-api | 4 | 40 |
| Held out | shortlinks-api, three new briefs | 3 | 12 |

No experimental-language runs: the Measure batch already describes them and they are not promised.
Pass: criteria 1 to 5 of section 2. A run that fails for a host cause (model server down, disk) is recorded and
replaced, not counted, and the count of such runs is reported.

### 5.2 Dates

| Date (JST) | What |
|---|---|
| Wed 12-02 | A1 starts on both slots. A2 put to the owner. B1-B5 start in parallel worktrees. Feature work in plan sections 3.0-3.6 stops |
| Thu 12-03 | First held-out readings (shortlinks-api, low brief). If they pass under 2 of 4, stop and diagnose before building further |
| Fri 12-04 | B1-B5 merged by evening; both suites; C1 freeze and tag; deploy at a run boundary |
| Sat 12-05 to Mon 12-07 | C2 RC batch. Nothing is deployed. Builders work only on the medium benchmark and D1 |
| Tue 12-08 | C3 decision. D1 medium-stop trials finish |
| Wed 12-09 | E1 packaging |
| **Thu 12-10** | **First two invited users, if every criterion is met** |
| Fri 12-11 to Mon 12-14 | If a criterion was missed: one fix bundle (2 days), re-run only the failed families 4 times each (1 day), re-tag |
| **Tue 12-15** | **Launch with one fix round.** Remaining invitations after the first users' first week |

### 5.3 Risks to the dates

| Risk | Chance | Cost | What to do |
|---|---|---|---|
| Held-out briefs come in well under 80% | the real unknown; I would not bet above even | 1-2 weeks: it means fixes are fitted to the families | read A1 on 12-03 before the freeze; the fix round then targets what the held-out runs show, not the old backlog |
| The RC batch loses 5 or more of 40 | low (current rate 3-7%) | one fix round, 12-15 | already in the plan |
| A blocker build slips or collides | medium: B1 and B4 both touch the verdict | 1 day | one builder for B1 and B4 in sequence if they share files |
| The freeze is broken by a "result-changing" deploy | medium: the last batch held, the runs before it did not | the batch is void | the 40-minute rule does not apply to the RC batch; a fault is filed |
| Host faults during the batch (memory, Docker disk, model server) | medium: each happened in the last week | replaced runs, half a day | `free -g`, `df` in a container and the build-cache prune before C2 |
| The owner's answers (A2) arrive late | unknown | day for day | everything except E1 can proceed without them; B1 can default to the envelope in 4.2 |

### 5.4 What to cut to hold 12-10

- Cut B4 (accept 8% silent edge loss, state it in the known limits) if it threatens the freeze.
- Cut `fullstack-bookmarks-py` and `web-todo` from the RC batch to save 8 runs only if the batch runs slow; I would
  rather keep them, since web-todo carries the newest silent loss.
- Cut the upgrade trial (D1 first half) to after the first two users; there is nothing to upgrade from yet.
- Do not cut: the held-out runs, the envelope notice and budget, the frozen batch, the install trial, the
  password rotation.

---

## 6. Top five risks to launch quality, and how to see each early

| # | Risk | Why I rank it here | Earliest signal |
|---|---|---|---|
| 1 | **The harness is fitted to its benchmark families.** About 1,900 fixes and 620 scored runs on 14 briefs that all carry an Interface section; the one held-out family unrun | every headline number depends on it and it has never been measured | A1 on 12-03: held-out full-hidden rate against the tuned 93%. A gap above 15 points is the alarm. After launch: every beta run's outcome and brief shape recorded, with consent |
| 2 | **A wrong product called "delivered".** Three silent hidden losses on Qwen since 11-24, three silent edge losses since 11-30, mutation score under 0.5 in 8 of 25 batch runs | the one failure a beta user cannot forgive and cannot see | `silent_loss` in every scored run; an alert the same hour, not at the batch's end. Per family: a mutation score under 0.4 over at least 6 conclusive mutants flags the run for a hand check. In the beta: a start-and-smoke of each delivered product on the user's machine from `HOW-TO-RUN.txt` |
| 3 | **Shipping a build nobody measured.** About 60 fixes a day; the deployed commit is 49 fixes past the batch; a fix bundle produced a new 34-minute failure within hours; a re-plan broke two green products inside the frozen batch | churn is the harness's main regression source, and the production-defaults suite cannot see run behaviour | the tag: the shipped commit equals the RC batch commit, checked by hash in the release notes. Any commit to `src/` after the tag voids the batch for the criteria it touches |
| 4 | **Unattended means watched.** Every run so far ran under a 15-minute audit by an agent with operator rights, on the owner's two-server model setup | a beta user has one server, one slot, and no agent | B3's intervention count in the RC batch, target zero; the install trial on a one-slot server; in the beta, the share of runs that end without a verdict in the first week, read daily |
| 5 | **A user's first brief is a medium one.** No size notice, no visible whole-run budget, two days to "failed" | it is the most likely first experience outside the benchmark, and it is 0 of 5 | the envelope notice firing on the medium brief in a test (B1); three medium trials that stop inside the budget with the accepted work downloadable (D1); in the beta, the share of started runs flagged outside the envelope |

Also worth watching, below the top five: one model class and quantisation behind all evidence (a user's model gets a
tier from the diagnosis; a weak tier already marks everything experimental, which is the right guard); pack pins
drifting behind registries (the nightly freshness report); host limits (memory and Docker disk each stopped runs
in the last week).

---

## 7. The existing plan: drop, defer, reorder

`docs/improvement-plan.md` should gain one section at the top, "Launch", holding section 5.1 of this report, and
everything below it should be marked "after the release candidate" unless listed under "pull forward".

### Pull forward (launch blockers the plan does not hold)

| Item | Where it came from | Why now |
|---|---|---|
| Held-out briefs, small part | launch review LR.41; never built | criterion 3 |
| Run the existing held-out family | `benchmarks/shortlinks-api` | criterion 3, costs nothing |
| A fixed-size frozen batch with intervals as the release rule | launch review LR.20, owner decision O5 of 11-16 | replaces "if all deliver correctly" (11-30), which two runs a family cannot support |
| Envelope notice and whole-run budget | launch review LR.42 (partly built as the sprint budget) | criterion 6 |
| A failed edge named in the verdict | Measure batch report, filed, not in the plan | criterion 2 |
| A scored medium benchmark | 11-24 medium review, "for the owner to decide" | stage 2 cannot be measured without it; not on the launch path |
| Owner: operator login, licence, hosted key, PF.1 slot size | plan section 4 | the first two block launch; the last two decide the medium path |

### Defer until after the first users (no launch criterion moves)

| Plan section | Item | Reason |
|---|---|---|
| 2 | Off-arms for about 90 switches; the four premium bundles' off-arms; the firing-signal work for 51 switches | 16+ runs a bundle and a changed configuration. Ship the measured configuration; measure arms after launch |
| 2 | `REVIEWS_WITHOUT_REASONING`, `NEAR_GREEN_REPLANNED_ONCE` defaults | both show a possible hidden-score cost in the register, on unpaired runs. Do not flip either between the batch and the RC: the batch measured them on. First arm to run after launch |
| 3.0 | Waves C, D, E (PA, PQ, UX items; co-development) | quality-of-life and brownfield; thorough-mode items serve a mode I advise labelling experimental |
| 3.1, 3.1a, 3.1b | WL.7, HK.11-HK.12, KS.5, KS.8-KS.9 | lookups: the local model called offered web tools 0 times in 24 runs; no launch number depends on them |
| 3.1c | KG.5-KG.10, PF.2-PF.5 | efficiency; time is already inside its criterion |
| 3.1d | TR.7, TR.8 | measuring pairs |
| 3.1e, 3.1f | IK, DX.8-DX.19 | other models. The launch promises one model class. Keep only "diagnose the served model again" (owner decision 4 of 11-27, one action between runs, before the freeze) |
| 3.2 | WS.6, product preview trial | adds a service; not needed to deliver a product |
| 3.3 | redundant reads (M12), M8, salvage extension, reasoning-cost counters, the per-role audit recheck | minutes, not outcomes |
| 3.3 | Rust routing; the stack-decision check ("SQLite via H2") | Rust and Java are experimental at launch |
| 5 | Language sweep and RC count for all languages | resume after launch, to promote Go, C#, PHP and Ruby from experimental on frozen data |
| 5 | Backing services E-G, Valkey, `net-floor` | already after the release candidate; keep there |

### Drop

| Item | Reason |
|---|---|
| 3.4 HR2: 21 planned switches, none in `src` | the plan's own rule ("build only if the measured cost is still present") has not been met for any in three weeks; the launch review asked for "dropped or rescheduled explicitly" (LR.65). Drop; a later review can re-propose one with a number |
| 3.6 rows with no trigger met (AZ, BB, BE, BI, BD, AQ, Pillars 9-10, Part 12 refactor, M-bash) | none has a module or a measurement; they make the plan look larger than the work |
| `QA_PROMPT_TRIMMED` | the plan's own verdict is "drop" |
| A sixth medium run in thorough mode on the unscored brief | section 4.3 |

### Reorder inside the fix backlog (from the Measure batch report)

1. Before the freeze, because they touch supported stacks or honesty: a failed edge named in the verdict (B4);
   record who decided a review (the batch found decisions attributed to the assigned reviewer, not the actor; a
   beta needs a true audit trail).
2. After the freeze: the escalated-sprint release with no code review (C#, 2 of 2 runs; experimental stack), unit
   tests set aside by the store reading its data folder at load (js), the unpassable locked test surviving the lock
   (wordstats-cli, verdict "known defects" on a right product), the acceptance author running the whole suite to
   rewrite one sprint's file.
3. Medium-only, after the benchmark exists: shared limits across suite files, the stage whose request leaves no
   room, `REREAD_AFTER_A_SUMMARY`.

---

## 8. Cross-cutting notes for the other three reviewers

- **Architecture or code quality:** `graph/workflow.py` (about 11,100 lines) took 76 commits in two weeks. The RC
  freeze is the natural moment to stop touching it; any structural work belongs after the tag.
- **Efficiency:** time is inside its launch criterion for small briefs. Efficiency work should not enter the RC
  commit unless always-on and already measured.
- **Model or context:** the medium evidence points at the 93K slot (section 4.1, reading 3). PF.1 is an owner
  server setting and may be the cheapest medium fix there is.
- **Process:** 1,166 commits since 11-16. A release needs a rule the loop does not have yet: after the tag, a fix
  goes to the next version, with no exception for "result-changing".

## 9. What this review did not establish

- Whether the fixes generalise (the point of A1 and B2).
- Which sandbox mode the batch ran in; I did not read `.env`.
- Whether a failed multi-sprint run lets the user download its accepted sprints.
- Hosted-model cost per run on today's harness.
- The envelope's exact criteria count; it should be read from the ledger before B1 is built.
- How many batch runs needed the audit agent's hand.
- I ran no test, started no run and inspected no container; every number is from the files named at the top.
