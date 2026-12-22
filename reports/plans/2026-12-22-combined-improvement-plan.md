# Combined improvement plan, 2026-12-22

Written for the owner. It combines today's three reports (the quality-plateau review, the deep review of the whole
harness, the landscape research), the unit-test escalation research, and every recommendation still open from the
reviews of 12-10, 12-12 and 12-16 and from `docs/improvement-plan.md`. Nothing was changed to write it. Dates are JST
and are estimates.

## 1. Summary

Small briefs build correctly about 94% of the time, and that figure has not moved in eight weeks because the hidden
tests cannot show more. The measures that can still move have not: the locked suite catches about 0.65 of deliberate
changes, 55% of the defects the reviews raise are left open, 21% of runs ship with a unit-test shortfall, and only 47%
of runs are a clean delivery. Two things caused this. Most fixes went to the harness's own verdict and records, not
to these four weak points; and no change was ever measured at a size that could show an effect (365 runs over 41
versions). Separately, the sandbox is not a boundary: code an agent writes can read the harness's secrets. The plan
closes the safety gap, builds four quality changes and the measuring tools as switches on one version, and then uses
the frozen week as one properly sized experiment that says, per change, keep or park.

## 2. Urgent safety items (before any outside user)

Source: deep review section 8. None of this is needed for the owner working alone; all of it is needed before an
invitation.

| # | Item | Who | Size |
|---|---|---|---|
| U1 | Remove the orphaned Docker socket proxy (`langchain-docker-proxy-1`, created 11-17). It answers without a login on the compose network and allows container creation: a route from agent-written code to the host. | Operator, on the owner's word (it is a container on the owner's machine). Minutes. | S |
| U2 | Run every agent command in a per-run container that receives none of the harness's environment and mounts only that run's workspace. The container mode exists (`docker-compose.sandbox.yml`, `deploy/sandbox-broker`, `tools/sandbox.py`); creation goes through the body-checking broker. Outbound traffic at install time limited to package registries. | Build | L |
| U3 | One workspace root per tenant; a new user gets a tenant of their own, not the admin's. | Build | M |
| U4 | A standing escape test set, run inside the sandbox on every deploy: read the first process's environment, reach the proxy, the database, another run's folder. All must fail. This is U2's and U3's test that fails on the old code. | Build | S |
| U5 | Rotate every secret once U2 is live (signing secret, admin password, database password, settings key) and the operator login, which is in tracked `docs/HANDOVER.md`. | **Owner** | - |
| U6 | Serve through the production compose file (TLS), not plain HTTP on every interface. The build prepares and tests it; the switch-over is the owner's. | Build, then **owner** | S |
| U7 | Licence, notification target, invited users (12-17 decision R7, still open). | **Owner** | - |

U2 changes how every command runs, so it goes in before the freeze and is proven on every stack pack
(`verify_packs`) and in the shakedown day. If it is not stable by the freeze date, my recommendation is to freeze
without it, invite nobody, and ship it at the first boundary after the week with its own regression batch.

## 3. What is built before the freeze

Ranked by expected effect on quality per unit of effort. Every item is general: no language, framework, product or
engine is named outside the stack packs. Every behaviour change has a test that fails on the old code; every new
prompt rule has the banned-word test. Items 2 to 5 ship **behind a new switch, off by default**, each one arm of the
frozen week. The owner's features (instruction injection, the parallel/linear toggle, the sprint summary, work
orders, templates, the Sprint Record) are untouched.

| # | Item | Problem and evidence | Change | Proof before it ships | Ships | Size, needs |
|---|---|---|---|---|---|---|
| 1 | **Measuring tools** | Clean delivery (47%) was never tracked; about 7 rig misses are scored as product losses; an off arm naming a built-in switch is silently ignored (plateau 2, 3, 5) | `scripts/loop/`, `scripts/bench/` only: a scorecard headline of clean delivery, locked-suite mutation score, defects closed and second-pass minutes, with intervals; a `rig_miss` outcome that is not a loss; the arm queue and a paired analysis per switch (section 4); the start refuses an unknown or built-in switch name; a source and outcome on every fix minute | Script tests on fixture batches; the old scorer calls a stored rig-miss run a silent loss | On (tooling) | M |
| 2 | **Strengthen the suite once, before the final lock** (arm A) | The suite is locked before the code exists and mutation findings may not touch it: 0.64 for 1,165 runs (plateau 4.1). The published method reached 0.89 on a local model in four rounds (research F4) | After the first green build the deliberate-change probe runs on the locked suite; its author may only add tests, up to four rounds; each must pass on the product, fail on the change, and quote the brief or interface sentence it holds, or it is refused. Browser suites included. `acceptance/mutation*.py`, the lock path in `acceptance/suite.py`, one new node | On old code a surviving change adds nothing to the locked suite. Offline: the step on 40 stored products of the weakest families, score before and after | Switch, off | M, needs 1 |
| 3 | **A finding closes on a check; a work order on a proof** (arm C) | 1,695 defects raised, 42% fixed, 167 reverts; 14% of fix minutes end in a fix; "work order N was not performed" in five families (plateau 4.3, deep 4) | A gating finding must carry a check that fails now; the fix visit starts from that check and ends when it passes or its budget is spent; a finding with no failing check in one try, or one that contradicts the brief, becomes a note; rounds stop when two change no test's state; each work order's stated change is verified before the milestone review. `graph/nodes/reviews.py`, `milestone.py`, `fixes.py`, `triage.py`, `observability/defect_ledger.py` | A unit test per rule. Offline: stored findings of 50 runs, the share that gets a failing check | Switch, off | L, needs 1 |
| 4 | **Run the product's unit tests when they are written** (arm D) | First run only in a remediation round; shortfall in 21% of runs; 24 of 294 runs escalated on them alone (plateau 4.4, escalation research) | Each test file is built and run when written and after each product rewrite; one that does not build or load goes back to its writer. `graph/nodes/building.py` and the drafting path | On old code a test file that cannot load passes drafting. Offline: of the 27 stored escalated workspaces, about 8 must be flagged at writing | Switch, off | M, needs 1 |
| 5 | **A reader of the brief that never sees the specification** (arm B) | About 15 of 22 real losses are a brief rule changed in the specification and then held by the suite; nine specification rules did not stop it (plateau 4.2). Independent information works, a second model does not (research F2) | A separate stage, shown only the brief, writes black-box examples and "for any" properties the brief states outright; they run against the built product at release; a disagreement with the locked suite is ruled for the brief and reopens that test. A new module in `acceptance/`, one hook in `graph/nodes/closing.py` | **Offline first, one day, no full runs:** the 22 stored losing products and 50 clean ones. It enters the week only if it catches 8 or more with at most 3 false alarms | Switch, off | M, needs 1 |
| 6 | **A measure with room to rise** | 30 of 39 families sit at 100% (plateau 5, research F9) | Rig-side only: per family 5 to 10 added hidden tests on rules the brief states in one sentence, each checked in both directions; a change-request rig on a stored product per family; two medium briefs with hidden tests | Stored products known to carry such a loss lose a point; clean ones do not | On (rigs, frozen with the week) | L, starts first |
| 7 | **Every switch says "reached" and "fired"** | 89 switches on in 100 or more runs with no firing record (deep 2) | A central "reached" record where a switch is read (`switches.py`); firing signatures in `observability/switch_firing.py`; a prose reader that cannot apply becomes a counted event | The register prints a number, not "no signal" | On (records only) | M |
| 8 | **Medium lane wired** | Seven medium runs, seven failures, none scored (deep 6) | Finish the chained-parts start (LF.2119 is not wired); budgets scaled from the measured brief; no sprint accepted with deferred criteria under the switch | Unit tests; one hand-cut trial | Existing switch `MEDIUM_BRIEF_AS_CHAINED_PARTS`, off | M, needs 6 |
| 9 | **A watchdog outside the chat session** | Only session crons watch the runs; orphan gaps average 34 minutes a run; products and transcripts are in no backup (deep 5) | A host timer checks model readiness, disk, memory and each run's last activity, resumes what is safe and writes an alert (target: U7). Products and transcripts join the nightly backup, encrypted | A stopped worker is resumed with no session open; the restore check restores a product | On (`scripts/`) | M |
| 10 | **Three whole-graph tests with a scripted model** | 19,594 tests, none runs intake to release (deep 5) | A clean run, a fix loop and an escalation replayed from captured transcripts; CI on the working branch | They catch a deliberately broken route | On (`tests/`); the freeze does not wait for it | M |
| 11 | **Money guards in the UI** | The paid-model box defaults to on; one unconfirmed click ended a $95 run (deep 6) | Paid options off by default and confirmed; the pin control asks first | UI tests | On (UI only) | S |

No build is needed for the fifth arm: `SPECIFICATION_SIZED_TO_THE_BRIEF` exists (LF.2122) and has never had a run.

**Bundles for parallel worktree agents** (no two touch the same files): (a) safety U1-U4 and U6; (b) item 1 and item
7; (c) item 2; (d) item 3; (e) item 4; (f) item 5 with its replay; (g) items 6 and 8's rigs; (h) item 9; (i) item 10;
(j) item 11. Each of c to f adds its node in a new module; the main session alone edits `graph/workflow.py` to
register them at the merge. One merge, both suites once, one deploy at a run boundary.

**Rules from today, no code:** no new specification rule for a single loss; no new switch beyond the four above;
fixes to the gate, scorer and records wait for a boundary.

**Estimated dates:** build 12-23 to 12-28; shakedown 12-29 (about 50 runs with the new switches all on and all off,
every pack verified, anything that breaks fixed); freeze 12-30 to 01-06.

## 4. The frozen week

**One version, no deploys.** The only exception is a bug that changes a run's outcome; if one is deployed, the runs
before and after are analysed as two blocks and never pooled silently. Rigs are frozen too; a suspected rig miss is
recorded as `rig_miss` and scored both ways.

**Five arms, each a switch, all tested at once.**

| Arm | Switch | Headline measure | Detectable move (80% power) | Runs needed per side |
|---|---|---|---|---|
| A | Suite strengthened before the lock | Locked-suite mutation score, 0.65 | +0.10 | 40 |
| B | Brief-only reader (if its replay passed) | Added-test score (item 6); disagreements raised and how many the hidden tests bear out | Real losses 6% to 3% needs 750 a side: not shown in a week | judged on the added tests and its false alarms |
| C | Findings close on a check | Defects left open per run (2.3-3.1); share fixed (42%); second-pass minutes | 1.5 fewer open | 55 |
| D | Unit tests run when written | Unit-test shortfall (21% of runs); clean delivery (47%) | 50% to 70% delivered | 95 |
| E | Specification sized to the brief | Architect output tokens (146,000 median); minutes to lock | - | 40 |

**Assignment.** Five of the six slots run small briefs: about 40 a day, 280 in the week, 240 planned as counted. A
queue is written and committed before the first run: all 39 families in rotation, each start taking the next line,
which sets each of the five switches on or off so that every switch is on in half of each family's runs and every
pair of switches meets in all four combinations equally often. Each switch therefore has about 120 runs on and 120
off, above every figure in the table, and the comparison is within family. The number of live runs is held at six
throughout, because server load changes the minutes. LF.2338 is on in every run (owner 12-22); its own effect needs
about 300 runs a side, so it is judged on its firing records (repairs kept against put back) and on how often it still
fires when arm D is on.

**The sixth slot** is the capability lane: the two medium briefs, chained parts on and off in turn, and
change-request runs on stored products. It sets a baseline (does a medium run finish; how many hidden tests pass). It
is too small to decide anything.

**Must hold, for every arm:** the share of runs passing every hidden and quality test is not more than 5 points
lower with the switch on, and real losses are not more frequent than chance allows. One safety look after day 2: an
arm that fails this is dropped from the rest of the queue (a queue edit, not a deploy). No look at effect before the
end.

**Decision rule, per arm:** *keep* (recommended on at release) if its headline measure moves by the detectable
amount with a 95% interval clear of zero and the must-hold line is met; *park* (stays off, code kept) if nothing
moves; *off and filed for redesign* if it costs hidden marks or more than 1.5 times the minutes. Interactions between
pairs are reported; a pair that is worse together than apart is not recommended together.

## 5. After the freeze

- One page per arm with its interval and verdict; the weekly scorecard switches to the four headline measures for
  good.
- Kept arms become the recommended defaults. No switch is deleted: the owner decides them at release, from a
  generated table (item 7) giving, per switch, runs reached, runs fired, and the arm result where one exists. My
  recommendation then: fired in no run of 300, remove; on with no measured effect, park.
- The next frozen weeks, in order: (1) repair strategy: at most three attempts, then rebuild the unit from a clean
  context, or two candidates in parallel chosen by the locked suite (research F7); (2) a design review that blocks
  with a check or is a note (70% of runs pass through "escalation"); (3) reasoning budget by stage; (4) the leaner
  framework defaults of Deep Agents 0.7.
- Carried in, built during the frozen week and deployed after it: the first-user path (a three-field form, resume
  for an interrupted run, operator pages hidden, one browser end-to-end test); typed gap records in the verdict;
  a net-line budget per bundle and structured replies in place of prose patterns; runner formats moved into pack
  declarations with the ratchet lowered every bundle; a sample of 20 to 30 tasks from a public
  specification-to-project benchmark as a second capability set.
- Owner's to start: a stronger hosted model on the review stages (one arm of 16; unmeasured since 12-12); the hosted
  medium run.

## 6. Every earlier recommendation

| Source | Recommendation | Disposition |
|---|---|---|
| 12-10 | B1, B3-B10 | Done (LF.2150-2180) |
| 12-10 | B2 "same brief, same pack"; a decision per skipped test; refusing a test outside the runner's pattern | Dropped: no recurrence recorded; reopen on a second case |
| 12-10 | M0 stage-snapshot replay through the hidden scorer | Carried in under item 1 |
| 12-10 | Specification sized to the brief | Arm E |
| 12-10 | Design revision as edits; reasoning budgets per stage | After the freeze (2), (3) |
| 12-10 | "Next to the brief" hidden tests | Item 6 |
| 12-10 | Budget on unit-test and mutant fixing | Superseded by items 3 and 4 |
| 12-10 | Clean-up pass; session scope; one closing review | Dropped for now: they move no headline measure |
| 12-10 | Drop list of switches | Waits for release (owner 12-22); item 7 gives the evidence |
| 12-12 | S1, C1 default-allow gate | Done (LF.2203, 2263, 2264); typed gaps carried in after the freeze |
| 12-12 | S2 no fix on one run; S3 no deploys into runs; C3 a frozen batch a week | Not held; now the method (section 4) |
| 12-12 | S4 remove unmeasured switches; T3 deletion period | Waits for release (owner 12-22); net-line budget after the freeze |
| 12-12 | S5, C4 held-out means never fixed against | In force; item 6's tests are written blind to the arms |
| 12-12 | S6 generated STATE; C2 precision per check; T1 gate replay; T2 scorecard | Done |
| 12-12 | S7 at most five items a review | Kept in spirit: four quality arms, the rest tools |
| 12-12 | C5 a third of capacity on medium and change requests | Carried in: items 6, 8 and the sixth slot |
| 12-12 | C6 rigs fail as "rig could not find" | Half done; finished by item 1 |
| 12-12 | C7 smaller pipeline arm | Arm E |
| 12-12 | C8 stronger model on judgement stages | The owner's; section 5 |
| 12-12 | T4 adapter kit; T5 generated support matrix | Kit and ratchet done; the rest after the freeze (T5 not verified) |
| 12-12 | T6 handover check from the adapter's commands | Superseded by the gate's run-backed blockers |
| 12-16 | C1-C5, C8 | Done (the record still holds 13 gaps a run; the design review's measured-false notes leave it under item 3) |
| 12-16 | C6 measure specification invention before another rule | Not followed; now item 6 measures it and item 5 replaces the rules |
| 12-16 | C7 a gate change ships with its replay | In force; this plan changes no gate |
| 12-16 | Q1-Q9 qualification and a repeat batch | Done once (failed on Q5 by one and Q9); superseded by section 4 |
| 12-16 | R1-R6, R8 | Applied or in force |
| 12-16 | R7 owner actions; R9 first users | Open: U5, U7; no invitation before U1-U5 |
| 12-16 | Beta outcome record and form | After the freeze, with the first-user path |
| Plateau | Items 1-6 | Section 4 and items 1, 2, 5, 3, 4, 6 |
| Plateau | Removals | Not planned (owner); the old mutation mechanism stays switchable beside arm A |
| Deep | 1, 3, 5, 6, 7, 8 | U1-U6; items 9, 3, arm E, 10, 7 |
| Deep | 2, 9, 4, 10 | Item 8 and the sixth slot; item 11 now; the rest after the freeze |
| Research | F2, F4-F6, F8-F10 | Shaped items 2-6 and section 4 |
| Research | F7, F11-F13 | After the freeze (1), (3), (4) |
| Research | A trained critic; an automated optimiser | Dropped: both over-fit without the capability set |
| LF.2337, LF.2338 | Broken test file fixed; late repair pass | Done; on in every run, judged as in section 4 |
| Plan 2 | "Two runs per family" arms | Superseded: that size detects nothing |
| Plan 3.0-3.6, 5 | Lookups, code graph, diagnosis, workspace, HR2 switches, older items | Parked unchanged: none is aimed at the four weak points |
| Plan 4 | Owner keys, tokens, model choices | Unchanged, the owner's |

## 7. What the plan does not do, and its risks

**Not done:** no switch is deleted; no prompt rule is added per loss; no second model is used as the independent
check; no hosted run is started; no roles or parallel writers are added for medium briefs; the gate, the verdict
tiers and the stack packs are left alone; the 180,000-line target is not attempted before the freeze.

**Risks.**
- *Six days of building is tight for four new mechanisms and the sandbox.* The shakedown day is the gate; an arm that
  is not stable is left out of the queue, not rushed.
- *Arms A and C can pin an invented rule.* Guard: every added test or check must quote a brief or interface line;
  refusals are counted.
- *Arm B shares the model's blind spots.* The offline replay answers this in a day, before any run is spent.
- *Five arms at once can interact.* The balanced queue lets pairs be read; the research found all-on is not always
  best.
- *The week can end with nothing moved.* That is a result: it would mean the limit is the model on the review
  stages, and the next step is the owner's hosted arm.
- *A crash-class bug during the week.* One deploy, two blocks, stated in the result.
- *The capability rigs slip.* Then arms are judged on internal measures only, and arm B has no fair measure; item 6
  starts first.
