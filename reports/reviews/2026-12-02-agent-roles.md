# Deep review, part: agent roles (2026-12-02)

One of four parts. Read only: nothing in `src/`, `tests/`, Docker, runs, models or git was touched. Sources: the 26
Measure-batch runs that have a KPI file (`data/kpi/run-*.json`, harness `18602eb`; the two without are notes-api-java 2
and notes-api-rust 2), their bench files (`data/bench/`), `reports/audits/2026-11-30-measure-batch.md`, the product
reviews of 12-01/12-02, the audits of 11-25, 11-29 and 11-30, `docs/PRODUCT.md` sections 2-3, and the role modules in
`src/app/agents/` and `src/app/graph/`. Times are JST.

## 0. Executive summary

**The question is no longer whether the roles can build a small product: 26 of 28 batch runs passed every hidden
test. It is what the roles cost, how often their judgement is wrong, and why they stop working past a small brief.**

1. **Product code is 7% of the model time.** Over 26 runs (1,883 model minutes, 5,525 calls, 168M input and 11.7M
   output tokens): fixing 30%, design and planning 30%, the acceptance suite 21%, reviews after the build 8%,
   unit-test writing 4%, writing the product (drafting and builders) 7%. Fixers closed 63 of 206 defects (31%) in
   219 fix stages; 125 were left open.
2. **Four roles produce almost nothing that changes a result on a small brief, and cost 13% of model time**: the
   scrum master (4.2%; 24 of 26 runs can only have one sprint), the specialist advisors and their advice review
   (3.2%, and they double the criteria: a 9-behaviour brief becomes 18 criteria), the architecture reviewer (5.5%;
   no batch fault traces to a design finding, and its open findings are 26 release gaps in 10 runs). The owner's rule
   stands: each is removed or narrowed only after a measured ablation, one at a time (section 3.5).
3. **Review findings are wrong in both directions.** False findings block (the 12-01 medium run: four false blocking
   suite findings; the contradiction check: 31 of 31 sampled false; milestone review: "changes required" on 5 of 8
   delivered sprints). True findings do not bind (M notes-api 1: a code review named the fault that cost 5 of 9
   hidden tests, and the two unit tests that caught it were set aside). The cause is one design gap: **a finding is
   prose, not a check that can be run.**
4. **One role is missing and it is the one the launch needs most: an independent verifier of the verdict.** Verdicts
   were right in 24 of 28 runs; two more runs since lost a brief edge silently (textkit-lib 1, R notes-api-java 1).
   Every role downstream of the specification inherits its misreadings; nothing reads the brief again at release and
   tries the product against it. Section 3.3 specifies the stage (one stage, about 10 calls).
5. **The "large brief" failure already happens on small briefs.** Four runs hold 303 of the 400 technical-lead calls
   (71-89 calls each, 2.3M-3.8M input tokens each) and are four of the five slowest runs (127-217 minutes). One
   milestone review made 71 calls. The medium run's 160-step lead is the same loop, larger. Fixing the lead's
   request shape helps launch on small briefs too.
6. **Model assignment is one switch for 14 stages.** `GraphContext` has one `judgement_model`
   (`src/app/graph/context.py:36`), so a hosted judge cannot be given to three stages without also paying for the
   fixers and test rounds. A per-stage map is the precondition for any hybrid. With it, a hybrid of design, QA lead,
   reviews and the new verifier costs about **$0.10-0.22 a run on Claude Haiku 5.5, $2.00-4.40 on Claude Sonnet 5.5
   and $3.90-8.90 on Claude Opus 5.5** at the batch's real token counts (section 4). The 11-19 hybrid runs showed judgement on
   a hosted model does not rescue a weak build; the batch shows the local build no longer needs rescue on the
   supported matrix. So the stronger model belongs where judgement is the product: design, the verdict, and the
   third attempt at a stuck defect (0 of 11 fixed locally).
7. **Prompts: the system prompts are small (2,000-13,000 characters); the requests are the bloat** (the lead's:
   168,846 characters against a 77,271 target). The conflicts that matter are in section 5: the lead is told to
   copy the contract into every work order and to have unit tests written before the code; the seed rows for
   TypeScript and Python name tools the image does not have.

**The smallest changes with the largest effect, in order** (detail in section 7):

| # | Change | Why | Size |
|---|---|---|---|
| 1 | Release verifier stage, working from the brief alone | closes silent losses and "partly right" verdicts: the launch criterion | M |
| 2 | A blocking finding carries a runnable check; the harness runs it | ends false blocks and ignored true findings in every review role | M |
| 3 | The lead names contract lines by id and stops copying them; a re-plan is a delta | the 71-89-call lead loops; the medium run's 160 steps | M |
| 4 | Unit tests written by the file's builder after it compiles; no "contract first" testing order | Java 20 failing, JS 12 set aside, Ruby 2 +105 min | M |
| 5 | Per-stage model map, then one hybrid arm (owner's approved Haiku budget) | precondition for any hosted judge | S + runs |
| 6 | Ablations, one at a time: scrum master at one sprint; advisors off under 20 criteria; architecture review on the harness checks alone | up to 13% of model time, fewer criteria, fewer gaps | S each + runs |
| 7 | Seed and prompt corrections (section 5, eight items) | removes guidance that contradicts the sandbox | S, no measurement for copy changes |
| 8 | Medium briefs: 182K slots (owner action PF.1), lock-time regression gate, limits table in the contract | the 12-01 failure causes | S-M |

Items 1-4 and 7 need no owner decision. Item 5 spends hosted money (owner starts hosted tests). Item 6 is the owner's
decision 3 of 11-18 (measured ablation). Item 8's first part is an owner action already listed in the plan.

---

## 1. How this was measured, and its limits

- **Tokens and calls per stage** are exact: `stages[]` in each run's KPI file (calls, input, cached, output,
  identical calls, redundant reads). Stage names were grouped by role (`defect_fix_*` = fixers, and so on).
- **Minutes per role are estimated**, because transcripts live in the worker's volume and `loop.sh timing` runs
  inside the worker, which this review did not touch. A two-term fit over the 26 runs, model minutes = 10.8 x
  uncached input (millions) + 99.1 x output (millions), explains the runs' model-busy minutes with R^2 = 0.995. One
  output token costs about nine times one uncached input token. Shares below use that fit. The 11-29 deep review's
  measured shares on 13 other runs agree (fixers 35%, suite writer 12%, architect 9%, lead 8%).
- **Not available:** per-stage data for the medium run (run-9e390449 has no KPI file); per-finding truth for the
  batch's review findings (taken from the audits of 11-25 and 11-29 and the batch report); thorough-delivery roles
  (code reviewer, test engineer) make no model call on the batch's fast runs.
- Hosted prices are those in `src/app/observability/cost_tracker.py:85-100`, which match the current price list:
  Haiku 5.5 $0.10/$0.50 per million tokens in/out (prompts up to 100K tokens), Sonnet 5.5 $2/$10, Opus 5.5 $4/$20,
  Fable 5.2 $8/$40. Token counts are the local server's; a hosted tokenizer may count up to about a third more.

## 2. The roles: what each is for, what it costs, what it adds

26 batch runs. "Runs" = runs in which the role made a model call. Minutes are the estimate of section 1.

| Role (stage) | Purpose | Runs | Calls | Input M | Output K | Est. model min | Share | Value seen in the batch and audits |
|---|---|---|---|---|---|---|---|---|
| Fixers (`defect_fix_*`) | fix each tracked defect, measured, kept or reverted | 25 | 1,696 | 51.0 | 3,501 | 567 | 30.0% | 63 of 206 defects fixed, 22 reverted, 125 left open. 11-29: a fixing visit takes 1.5 min, a failing one 4.8; third or later attempt fixed 0 of 11. Necessary, and the largest waste. |
| Suite writer, QA (`acceptance_author*`) | write the acceptance suite from criteria and contract | 26 | 1,066 | 33.6 | 1,639 | 280 | 14.8% | The suite is what makes a run deliverable; 11-29: repairs cost 1.65 times the first writing. Suite strength is weak where measured (0.25-0.42 on four batch runs). |
| Principal architect | specification, ADRs, interface contract | 26 | 290 | 3.0 | 1,523 | 182 | 9.6% | Everything is built from it. Almost all output (58,600 tokens a run), no reading loop. |
| Technical lead | work orders for one sprint; re-plans | 16 | 400 | 16.0 | 724 | 133 | 7.0% | First plans are cheap. Re-plans: four runs hold 303 calls and 12.9M input; 85 identical calls. 11-29: active minutes by lead plans, median: none 35, one 67, two 97, three or more 140. Two batch re-plans on a green suite broke the product (PHP 2, Ruby 2; answered by LF.1900-1902). |
| Architecture reviewer | independent review of the specification | 26 | 148 | 5.0 | 828 | 105 | 5.5% | 11-25: asks for changes on 9 of 11 first drafts. Batch: 26 "escalation left this open" gaps in 10 runs plus 9 "says opposite things" settlements; no filed batch fault traces to a design finding. Value not shown. |
| QA lead (`acceptance_review`) | judge the suite before the lock | 26 | 168 | 6.1 | 644 | 99 | 5.2% | 11-29: of 16 blocking "cannot pass" findings 11 were true, 6 of 7 repairs right: the best-performing judge. Its non-blocking findings (33 "locked with this open" gaps in 9 runs) are mostly true and never acted on. |
| Unit-test writer (`specialist_testing_*`) | the testing work order | 11 | 448 | 20.1 | 235 | 82 | 4.3% | Reads 86 tokens for each one it writes. Its tests caught the one real batch fault (notes-api 1) and were set aside; they also cost Ruby 2 about 105 minutes, shipped 20 failing on Java 1 and had 12 set aside on JS 1. Lifts mutation strength (tasks-api 2: 0.33 to 0.83 with unit tests). |
| Scrum master | split into sprints | 26 | 115 | 3.8 | 574 | 80 | 4.2% | 24 of 26 runs have 18 or fewer criteria, where fast delivery allows one sprint. 54 of 115 calls identical to an earlier call. |
| Builders (`specialist_backend`, `_ui_ux`, `_database`, ...) | build work orders in the agent loop | 9 | 345 | 15.6 | 162 | 69 | 3.7% | Writes the product on re-planned sprints. |
| Drafting | one file a call from the specification | 26 | 275 | 2.7 | 400 | 68 | 3.6% | Writes the product's first version in every run: the cheapest productive stage. |
| Milestone reviewer | accept, change or block the sprint | 18 | 123 | 5.3 | 353 | 63 | 3.3% | 11-25: "changes required" on 5 of 8 delivered sprints; the evidence gate decides anyway. tasks-api 2: 71 calls, 3.2M input in one run. |
| Security reviewer | security and reliability findings | 18 | 69 | 2.6 | 288 | 46 | 2.4% | 11-25: 5 of 6 findings on one review were not about security (PA.17 since). No batch result changed by one. |
| Specialist advisors (`consult_*`) | advice before the specification | 26 | 161 | 0.9 | 256 | 31 | 1.7% | Cheap to ask, costly downstream: every adopted item becomes specification, criteria, tests, review load. |
| Advice reviewers | was adopted advice built | 16 | 35 | 1.1 | 183 | 28 | 1.5% | One batch gap ("BE-3 partial PUT not built"), which the brief did not ask for. |
| Tools and models architect | compare frameworks, storage | 26 | 65 | 0.5 | 193 | 22 | 1.2% | Little on a brief that names its stack. |
| Suite dispute | rule on locked tests no product can pass | 9 | 21 | 0.7 | 97 | 15 | 0.8% | 5 batch runs had tests reclassified; restart tests are reclassified repeatedly (C# 1, Go). |
| Code review after an escalation (one call) | read the diff of a sprint accepted at an escalation | 8 | 8 | 0.1 | 72 | 8 | 0.4% | Named the notes-api 1 fault. Skipped on C# 1 and C# 2 ("no review read the product's code"). |
| Stack selector, product manager, escalation, research brief | intake, stack, last-rung decision | 26 | 92 | 0.5 | 73 | 13 | 0.7% | Cheap. Intake assumptions are 100 of the 255 release gaps (39%). |

Totals a run: 213 calls, 6.5M input (60% served from cache), 0.45M output, 72 model minutes, 88 active minutes
(mean; median run 150 calls, 3.9M input).

By kind of work:

| Kind | Roles | Share of model time |
|---|---|---|
| Fixing | fixers | 30.0% |
| Design and planning before code | product manager, tools, stack, advisors, architect, architecture review, scrum master, lead | 29.7% |
| Acceptance suite | suite writer, QA lead, dispute | 20.8% |
| Reviews after the build | milestone, security, advice, code review | 7.6% |
| Writing the product | drafting, builders | 7.3% |
| Unit tests | unit-test writer | 4.3% |

## 3. Do the roles need an update?

Yes, in four ways: one role is missing, findings need a different form, three hand-offs lose more than they carry,
and four roles should be ablated on small briefs.

### 3.1 Which review stages produced false findings, and which caught things

| Judge | False or useless | True and useful | Reading |
|---|---|---|---|
| Mechanical suite checks (before the QA lead) | Medium run 12-01 10:40: four blocking findings false, fourteen such in one file (ids from records a helper sent; LF.1891). 11-24: a false check finding kept a right Go suite in repair until the budget ran out. | Statically caught cannot-pass tests (LF.1710) | A harness check that blocks must be as precise as a compiler. `check_precision.py` exists; a check under a set precision should not gate. |
| Contradiction check on the specification | 31 of 31 sampled findings false (192 in 42 runs); the batch still shows 9 settlements ("unknown fields", "handle gracefully", "trailing hyphens") | none found | Still printing after LF.1633. Demote to a note in the design record; never a release gap. |
| Architecture reviewer (model) | 9 of 11 first drafts sent back; open findings shipped as 26 gaps in 10 batch runs; none linked to a failure | 11-25: 3 of 9 serious findings were real contradictions | Cannot block in fast delivery (two revisions, then build), so its cost buys gap text. |
| QA lead (model) | about 5 of 14 cannot-pass claims false, 5 satisfiable | 11 of 16 blocking findings true; 6 of 7 repairs right | Keep. Its "checks too little" findings are right (weak suites) and should go to the suite writer as added tests, not to the gap list. |
| Milestone reviewer (model) | 5 of 8 "changes required" on delivered sprints; verdict overridden by the evidence gate | not shown | Its judgement is replaced by evidence already. Give it the evidence job properly (3.2) or ablate. |
| Security reviewer (model) | 5 of 6 findings not security | not shown in the batch | Merge with code review on small briefs (3.5). |
| Code review, one call (model) | web-todo-react 10: a finding read from the diff alone, false; wordstats-cli 1: a major finding open while every hidden test passes | notes-api 1: named the shared-connection fault exactly | Right once where it mattered and nothing acted on it. |
| Unit tests (written by the testing role) | Java 1: 20 fail on a mock never registered; JS 1: 12 fail on a store read at load; Ruby 2: rewrite cycles | notes-api 1: the two concurrent-create tests were the only thing that saw the fault | The strongest and the noisiest signal. The noise comes from how they are written (3.4). |
| Harness probes and smoke (no model) | contract probe on signed routes (fixed 11-19) | tasks-api 1: 18 tests answered 500, fixed in 5 minutes; C# 5: the concurrent-write probe named the one quality test lost | The best value per minute in the pipeline. |

Design findings left open at escalations: in thorough delivery a gating finding waits for a person (correct); in fast
delivery they ship as gaps. 23 of 42 runs (11-29) and 10 of 27 here carry them. Nobody downstream reads them, and the
verdict lists them beside real defects.

### 3.2 A finding must be a check that can be run

The pattern in every row above: the harness cannot tell a true finding from a false one, so it either trusts prose
(false blocks) or trusts the green suite (true findings ignored). `agents/severity.py` and
`agents/finding_category.py` already ask for evidence in words. Make it executable:

- A blocking or major finding from any reviewer (QA lead, code, security, milestone, advice) carries one **check**:
  a request and the expected answer, a command and its expected output, or a test body of a few lines.
- The harness runs the check against the started product (the probe runner and the unit runner exist).
  **Fails: the finding is proven** and blocks even beside a green suite, with the check kept as a regression test.
  **Passes: the finding is closed as not shown.** No check: it is a note and never gates or reaches the verdict.
- notes-api 1 under this rule: the review's finding becomes "16 creates at once all answer 201"; it fails; the
  sprint is not settled on the sequential suite. web-todo-react 10's false finding becomes a check that passes and
  disappears.

This is a change to five roles' answer schema and one runner call, not a new role. It replaces the judgement in
"is this finding real" with a measurement, which is what the local model is weakest at and the harness best at.

### 3.3 The missing role: a release verifier that reads only the brief

Evidence: verdicts 24 right, 3 partly, 1 wrong of 28; then R notes-api-java 1 delivered with a brief edge lost and
"nothing in the release gaps names it"; textkit-lib 1 the same. In the three "partly right" cases the verdict named
defects or cuts that do not show in the product. The mean run ships 9.4 gaps, of which 39% are intake assumptions,
13% suite notes, 11% mutation survivors, 10% open design findings: a reader cannot find the one that matters.

Every existing judge reads the specification or the criteria. An error made at intake or design (a limit the brief
never set, an edge the criteria dropped) is inherited by the suite, the builders and every review. The hidden tests
are written from the brief; so must the verifier be.

| | |
|---|---|
| When | at `release`, after the locked suite passes and before the verdict is assembled (`graph/delivery.py`) |
| Reads | the brief, the README's run instructions, the started product. Not the specification, criteria, suite or code. |
| Does | (1) lists each behaviour and each edge the brief states or plainly implies (empty, missing, malformed, long, repeated, concurrent, after a restart: the families the edge probes already know); (2) writes one black-box check for each, in the form of 3.2; (3) the harness runs them against the as-delivered start; (4) for each existing gap that claims a defect, writes a check or marks it "not shown". |
| Output | `brief_checks` (passed, failed with the answer seen); the verdict's cuts and defects are only those with a failing check; everything else moves to a "notes" section of the handoff |
| Cost | one stage, about 10 calls; the inputs are small (a brief of 2,000-6,000 characters), so it fits any window |
| Model | the strongest available; this is the one stage where a hosted judge pays first (section 4) |
| Fails safe | a failing brief check holds the release once (the existing `release_attempts` path, to the lead with the check as evidence); a second failure ships it as a named cut. It can never mark a failing locked test as passing. |
| Proof | replay on stored batch workspaces: it must name the underscore in textkit-lib 1 and the malformed JSON in R notes-api-java 1, and raise nothing false on the 24 right verdicts. That replay needs no new run. |

The existing `EDGE_PROBE`, `WRONG_SHAPE_BODY_PROBE` and round-trip probes stay: they are the deterministic half.
The verifier is the half that reads what this brief says. Without the verifier the "verdict right" figure cannot be
improved by any amount of work on the other roles, because nothing else looks at the brief at the end.

Other candidate roles, checked and not recommended as roles:

- **Cross-sprint regression.** The need is real (medium run: sprint 3's test file made 23 earlier tests answer 429)
  but it is a gate, not a role: at each sprint's suite lock, run every earlier locked test against the accepted
  product with the new files present and no product change; any earlier test that passed at the last acceptance and
  fails now is the new tests' fault and goes to the suite writer. LF.1894-1897 do this for refusals by a limit
  (three or more tests answering 429); generalise it to any failure at lock time. No model call.
- **Data limits and contract consistency.** Also a table, not a role: the specification's contract gains a `limits`
  section, one line per limit (rate, quota, most length, page size, timeout): the value, the brief line it comes
  from or "added", the setting that changes it, and the value the test server uses. The harness then compares the
  number in the criteria, the contract and the product's default (the medium run had 5 in the criteria and 100 in
  the product) before the suite is locked. The architect writes it; `_a_limit_the_brief_never_sets` and LF.1269
  already cover part.
- **Release and handoff.** `release_docs.complete_the_handoff` does it mechanically and handoff scores 1.0 on most
  batch runs. Nothing to add but the verifier's notes section.

### 3.4 Hand-offs that lose more than they carry

1. **Architect to lead to builder: the contract is copied twice.** The lead is told to copy "the exact contracts ...
   from the specification" into every work order's `interfaces` so that the builder can work "without the
   specification in front of them" (`agents/technical_lead.py:886-897`). The builder's request is then given the
   specification's entries for its files anyway (`specialists.specification_for_the_work_order`, 16,000
   characters). The copy costs the lead's output (45,000 tokens a run where it plans, at nine times the price of
   input) and is a second, drifting version of the contract. Fix in 5.2 item 1.
2. **Lead to unit-test writer: tests before code.** The lead's prompt asks for one `testing` work order that
   "writes the automated tests ... while the code is written - contract first, not after"
   (`technical_lead.py:907-909`). The writer cannot run what it writes against code that does not exist yet, cannot
   change product files, and reads 86 tokens per token written. The measured results: tests that mock what was
   never registered, tests that fix the store's location at load, rewrite cycles. Fast delivery's drafting already
   does the right thing (`drafting.ITS_OWN_FILE`: a unit test drafted beside its file). Make that the only form:
   the builder of a file writes that file's unit tests once it compiles; the separate testing work order goes in
   the agent loop too. The testing role remains as QA (the suite) and the test engineer (the round).
3. **Reviewer to lead to builder: a finding crosses two prose hand-offs** (finding, revision comment, work order)
   before anyone can act, and the lead's re-plan is the most expensive call in the run. With 3.2 a proven finding is
   a failing check and goes straight to the fix path as a defect with its evidence; the lead is not in that path.
4. **Advisors to architect to advice reviewers to milestone to lead.** Four hand-offs to deliver items the brief
   did not ask for (the batch's one such gap: "partial PUT support"). See 3.5.

### 3.5 Roles to ablate on small briefs (owner decision 3 of 11-18: measured, one at a time)

Each is a per-run `SWITCHES_OFF`-style arm of two runs a family on one SHA, judged on hidden tests, brief edges,
verdict right, minutes. Order by expected gain:

| # | Ablation | Expected | Risk to watch |
|---|---|---|---|
| A1 | **Advisors and advice review off where the brief yields 20 or fewer criteria** (or `ADVICE_SIZED_TO_THE_BRIEF`, built, never measured, as the milder arm) | 3.2% directly; fewer criteria (18 for a 9-behaviour brief today), so a smaller specification, suite and fix load: the indirect gain is the larger one | quality tests (edges) must hold: advisors may be where "refuse an empty title" style edges come from. The verifier (3.3) is the backstop. |
| A2 | **Scrum master skipped where only one sprint is allowed**: the harness writes the one-sprint plan (goal from the intake, every criterion in it) | 4.2% (3 minutes a run), 54 identical calls | the sprint goal text the lead reads; advice placement is trivial with one sprint |
| A3 | **Architecture review as harness checks only in fast delivery** (the checks it already adds after the model: dropped measure, deferred brief feature, contract lines nothing reads, added limit), no model review, no revision loop | 5.5% plus the revision's architect calls; 26 fewer gaps | designs that cannot start. Not the rejected item "skip the second design pass when findings are contradictions": this arm removes the model review, keeps every mechanical gate, and is judged on runs. If the hybrid arm (section 4) runs first, the alternative is one review by the hosted judge. |
| A4 | **Security review and code review as one call** on a brief under 20 criteria: one reader, two sections, findings as checks (3.2) | 2.4% less; the C# "no review read the code" hole closes because one review always runs | none seen |
| A5 | **Milestone review as the harness's evidence gate alone** once 3.2 is live (proven findings block; nothing else does) | 3.3%; removes the 71-call loop | only after 3.2: today it is the only place a reviewer's finding can hold a sprint |

Do not ablate: the QA lead (most precise judge), suite dispute (needed for cannot-pass tests), the product manager
and stack selector (cheap, structural).

Owner features are untouched by all of this: role injection, the parallel/linear toggle, the sprint summary, work
orders, templates and the Sprint Record stay. A2 keeps the sprint plan and Sprint Record; it changes who writes a
one-sprint plan.

## 4. Model assignment for the product's roles

### 4.1 What exists

`GraphContext` carries `model`, `planning_model`, `judgement_model`, `building_model`
(`src/app/graph/context.py:36-38`). Every judging stage shares the one judgement model: architect, architecture
review, QA lead, suite writer in thorough delivery, test rounds, **fixes**, the reviews, dispute. Builders move to it
after two failed fixes, a revert or a retried sprint (`the_build_model`, `the_model_for_this_attempt`,
`context.py:43-108`). The loop runs `FRONTIER=false`, so all four are the local Qwen.

So "a hosted judge for a few high-leverage stages" cannot be configured today: naming a judgement model also moves
the fixers and, after any re-plan, every builder. That is what happened on 11-19 (146 Haiku calls on a "judgement
only" Rust run). **Precondition: a per-stage map** (a setting `stage -> tier`, default today's behaviour), read in
the one place each stage picks its model. Small, and it makes every arm below a configuration.

### 4.2 What the evidence says about where strength matters

- 11-19 hybrid arms (Haiku 5.5 judging, local building): full scores on tasks-api and web-todo (one false
  acceptance), C# 3/9, Rust only after the build moved up. "The build model carries the hard languages."
- 12-01/02 batch, local only: 26 of 28 full hidden scores including C#, Rust, Java, Go, PHP, Ruby. The build no
  longer needs rescue on small briefs. What is left is judgement: verdicts (4 of 28 not right, 2 more silent
  losses), false findings, stuck defects (third attempt 0 of 11), and reading stages that loop.
- A stronger hosted model also has a window more than ten times the local slot (93K tokens, 32K held for the
  reply). The stages that fail on the medium brief are reading stages starved of room.

### 4.3 Recommendation by role

| Role | Launch model | Why |
|---|---|---|
| Drafting, builders, unit tests by the builder | local Qwen | 7% of time, delivers; the pack and compiler feedback carry it |
| Fixers, first and second attempt | local Qwen | first attempt fixes 37%, second 26%; volume is too high to pay for (3.2 x the next role) |
| Fixers, third attempt at one defect | **hosted judge** (or stop) | 0 of 11 locally: today's third attempt is pure waste; one hosted diagnosis-and-fix call is the cheapest strong-model use in the run |
| Suite writer | local Qwen | volume (1.3M input a run); precision comes from the QA lead and the mechanical checks |
| Product manager, tools, stack, scrum master, advisors | local Qwen | cheap, structural, or ablation candidates |
| Principal architect | **hosted judge** | every later error multiplies from here; output-heavy (58,600 tokens a run), almost no input: cheap on a hosted model |
| Architecture review | hosted judge if kept (A3) | one review by a stronger reader than the writer's peer |
| QA lead and dispute | **hosted judge** | decides what "done" means; 5 of 14 cannot-pass claims false locally |
| Release verifier (new) | **hosted judge** | the verdict; small inputs |
| Milestone, security, code review | local Qwen once findings are checks (3.2); else hosted | with runnable checks the model's precision matters much less |
| Technical lead | local on small briefs; **hosted on a brief past the room** | the 1M window removes the loop outright while the request split (section 6) is built |

Which hosted model: start with **Claude Haiku 5.5** (`claude-haiku-5-5`) because the owner approved it, about $25 of
the $30 is unspent, and it has already run through the harness. Move the architect and verifier to **Claude Sonnet
5.5** (`claude-sonnet-5-5`) only if the Haiku arm leaves verdict precision where it is. Before any Sonnet 5.5 or
Opus 5.5 arm, check two API rules against `src/app/models/` and `agents/thinking.py`: those models reject a forced
tool choice (`any` or a named tool) and reject switched-off thinking, and the harness sends `tool_choice: required`
on every call of a stage with an answer tool (`models/named_answer.py:3-4`) and runs reviews with reasoning off
(`REVIEWS_WITHOUT_REASONING`). Unverified whether the provider layer already adapts; a 400 on every call would be
the result if it does not.

### 4.4 What a hybrid costs a run (real token counts, 26-run mean)

Cost = uncached input at the input price + cached input at a tenth of it + output at the output price, on the
batch's per-role tokens. The mean run is 6.5M input and 0.45M output; the largest (tasks-api 2) is 3.8 times that.

| Hosted set | Calls a run | Haiku 5.5 | Sonnet 5.5 | Opus 5.5 |
|---|---|---|---|---|
| Architect | 11 | $0.04 | $0.81 | $1.61 |
| Architecture review | 6 | $0.03 | $0.50 | $1.01 |
| QA lead + dispute | 7 | $0.03 | $0.59 | $1.18 |
| Milestone + security + advice + code reviews | 9 | $0.04 | $0.77 | $1.55 |
| Release verifier (estimated: 10 calls, 60K input, 8K output) | 10 | $0.01 | $0.20 | $0.40 |
| Third attempt at a stuck defect (one fix stage: 233K input, 16K output; assume one a run) | 8 | $0.02 | $0.37 | $0.75 |
| **Recommended hybrid: architect, QA lead, verifier, third attempt** | 36 | **$0.10** | **$1.97** | **$3.94** |
| Everything that judges, without fixers (adds architecture review, reviews, scrum master, lead) | 70 | $0.22 | $4.43 | $8.86 |
| Today's single tier in thorough delivery (no verifier; also advisors, suite writer and all fixers) | 164 | $0.44 | $8.79 | $17.58 |
| Whole run hosted | 213 | $0.52 | $10.47 | $20.94 |

Read with these cautions. A large run costs 3-4 times the mean: the recommended hybrid stays far under the $8 run
ceiling on Haiku, reaches about $7.50 on Sonnet for the largest batch run and passes the ceiling on Opus (about $15),
while "today's single tier" on Sonnet would cost about $33 on a tasks-api run. Without prompt caching the figures rise by about two thirds. The measured 11-19 Haiku runs cost $0.18-$1.45,
above the Haiku column, because the build moved up too and prompts past 100K tokens are priced five times higher. A
medium brief has no token record; by run length it is at least ten times a small run (unverified), which puts a
medium run's recommended hybrid near $1 on Haiku and $20 on Sonnet, and a hosted lead on top.

A hosted call is also faster than a local one, but the saving is bounded by the roles moved: the recommended set is
about 16% of model time.

## 5. Role prompts and guidance

### 5.1 Where the size is

System prompts are not the problem: product manager 2,250 characters, tools 2,242, advisors 2,046, dispute 2,120,
code review 2,911, security 4,000, scrum master 4,999, QA lead 6,231, milestone 7,169, architecture review 8,321,
stack selector 9,168, lead 9,554, architect 13,044. `plugins/seed.py` is 34,440 characters in all, of which a run
gets its stack's rows.

The load is what is added to each call: tool descriptions (22,000-25,000 characters for a writer, 11-25 audit), the
framework blocks sent to every role including readers (14,000 characters on a custom stack), and the request itself
(the lead: 168,846 characters on the medium run, 140,000-159,000 on Medium 3, 151,000 on a tasks-api run). The three
switches built to shrink these (`QA_PROMPT_TRIMMED`, `REVIEWER_SHAPED_PLUGIN_CONTENT`, `LEAD_REPLAN_REQUEST_SMALLER`)
show the same figures in `docs/measuring.md` lines 50, 55 and 60 (hidden 1.00 on / 0.96 off, minutes 118.60 /
89.45, three runs each): they were on together in one arm, so none is measured. `REQUEST_BUDGET_FOR_EVERY_STAGE`,
the cut that fixes the lead's request, has zero runs in either arm.

And output is the expensive side: at nine times the cost of input per token, a rule that makes a role write more
(copy the contract, document for beginners, report everything) costs more than a long prompt.

### 5.2 Conflicts found

| # | Conflict | Where |
|---|---|---|
| 1 | The lead copies the contract into each work order "so the builder needs no specification"; the builder is given the specification's entries anyway | `technical_lead.py:886-897`; `specialists.py:961-1040` |
| 2 | The lead orders tests "contract first, not after"; the testing role may not write product code and is told to prove its work by running it | `technical_lead.py:907-909`; `specialists.py:1447-1453`; `tools/repository.py` (`_a_tester_changing_the_product`) |
| 3 | The lead: "if tests are failing, that is a blocker, not something to omit"; the harness sets failing unit tests aside beside a green suite and settles the sprint | `technical_lead.py:933-934`; `graph/unit_test_quarantine.py`, `graph/settle_when_green.py` |
| 4 | The lead: an architecture change is "a blocker for human review"; an unattended run has no person and nothing routes that blocker (unverified that any node reads it) | `technical_lead.py:935-937` |
| 5 | Seed, TypeScript: "Use `npm`, `pnpm` or `yarn`", "Rely on ... ESLint and Prettier"; the builder's prompt: "`make`, `pnpm` and `yarn` are not installed here" | `plugins/seed.py:25-26`; `specialists.py:458` |
| 6 | Seed, Python: "Use `pip`, `poetry`, or `uv`. Ensure dependencies are pinned"; "Rely on `ruff`, `flake8`, `black`, `mypy`"; the pack installs with one tool, and exact pins were just loosened by the harness (LF.1903-1905) | `plugins/seed.py:32-34` |
| 7 | Seed, React: "Context API or dedicated state libraries", "`React.memo` where required"; every role is told not to expand scope | `plugins/seed.py:40-42`; `agents/scope_discipline.py` |
| 8 | The testing role "define[s] and run[s] unit, integration, contract, end-to-end, accessibility, and security regression tests"; the acceptance suite is QA's alone and the page check owns accessibility | `specialists.py:1433-1434`; PRODUCT 3.4 |
| 9 | Builders: "Keep the output structured and concise" beside "explain purpose, inputs, outputs, control flow, failure behavior, and security assumptions" for any non-obvious code | `specialists.py:1457-1463`, `1516` |
| 10 | Incident stories inside system prompts (the lead's "163 model calls" paragraph; two in the scrum master's, one each in the stack selector's and architecture reviewer's): they are reasons for the maintainer, not instructions for the model | `technical_lead.py:920-924` and the others |

### 5.3 The eight highest-value changes

1. **The lead names contract lines by id; the harness expands them.** `interfaces` becomes a list of contract ids
   (the contract already has one strict line per route, control, command or call, each with its criterion). The
   builder's request is built from those ids. Removes conflict 1, cuts the lead's output by the copied text, and
   removes a place where the contract drifts. Test: a work order with ids yields a builder request holding exactly
   those lines.
2. **Unit tests belong to the builder of the file, after it compiles.** Remove the "one testing work order,
   contract first" rule from the lead's prompt and the plan check that requires it; a code work order's
   `test_cases` are written by its own builder in the same stage, after its files pass the language service.
   Removes conflicts 2 and 8. Measured on: unit tests set aside or shipped failing (target 0; batch: 4 runs), fix
   stages on unit-test defects, minutes of the slowest quartile.
3. **Seed rows state only what the image and the pack do.** TypeScript, Python, React, Node rows rewritten from the
   pack's own install, test and lint commands; no tool the image lacks, no optional architecture advice, pins as
   the pack sets them. A test that every program a seed row names is one the sandbox image has (the
   `image_programs` helper exists). Removes conflicts 5-7. Stack-specific text stays in `seed.py`, as the rules
   require.
4. **Findings as checks** in the five reviewer prompts and schemas (section 3.2). One shared rule in
   `agents/severity.py`, so it is one text, one banned-words test.
5. **Reading roles get no setup, install or command blocks, on every stack, always on past a size**: turn PA.5's
   shaping from a switch that was never measured alone into the default for roles with `can_write=False` whenever
   the framing exceeds a set share of the target; under it nothing changes. This is the small-and-large rule the
   owner set on 10-23.
6. **The beginner-documentation block goes to the documentation role only.** For the other builders it buys
   comments at nine times the price of input and conflicts with "concise". Copy change; no test needed under the
   owner's 11-17 rule.
7. **The lead's prompt tells the truth about failing unit tests and architecture changes**: failing tests are
   reported with their evidence (the harness decides what holds the sprint); a needed architecture change is
   returned in a named field that `_replan_or_escalate` reads, or the sentence is removed. Removes conflicts 3-4.
8. **Incident stories move from prompts to code comments**; each keeps its one-line rule. About 1,500 characters
   across four prompts; small, but it is text every call carries and the model treats as instruction.

Each new or changed prompt rule keeps the standing test for the banned words.

## 6. Team shape for large briefs

### 6.1 What does not fit

The slot is 91,776 tokens with 32,000 held for the reply; the opening target is about 77,000 characters
(`agents/request_budget.py:41`, ten working calls of room).

| Stage | Evidence | What overflows |
|---|---|---|
| Technical lead | Medium 12-01: request 168,846 characters, memory left about 19,000, 160 steps, no answer, resumed once. Medium 3: 12 plans in 4 visits, each a fresh 147,000-character request. Small briefs: 71-89 calls in four batch runs | the whole sprint in one request: all contract sections, all due criteria, advice, the last attempt, the journal, review comments, held code and tests |
| Suite writer | Medium 3: 462 calls, 74 summaries, 16.9 reads a file, 34% of the run's model time. First writing is by file since LF.1571; a repair is still one request | the whole suite and its failures in one repair |
| Test round (testing stage) | Medium 12-01: one file re-read for 20 minutes; the 11-30 review's case: 16 refused calls in 15 minutes, 40 of 40 calls, no answer | every failing test of every file in one conversation |
| Milestone review | tasks-api 2: 71 calls, 3.2M input | the sprint's whole diff plus all evidence |
| Memory | 19,000-60,000 characters left after the fixed request | fixed framing sized for a writer given to readers |

The common cause: these stages are asked one question about the whole sprint. They must be asked many small
questions, each about one thing, with the harness holding the whole.

### 6.2 Proposed decomposition (size-triggered: a stage whose request fits its target runs as today)

**Planning, in place of one lead call**

1. **Sprint outline** (the lead, one reading call). Given: the sprint goal, the due criteria as one line each, the
   contract as an index (id and one line), the file table with one line a file, the last attempt's failing criteria.
   Returns work-order headers only: title, role, files, criterion ids, contract ids. A request of about 20,000-
   30,000 characters on the medium brief.
2. **Work-order detail** (one call per header, side by side on the four slots). Given: its header, the contract
   lines its ids name in full, the outline of its files. Returns steps, edge cases, test cases, verification.
3. **Plan checks** by the harness as today (file ownership, coverage of the sprint's files, commands), with
   mechanical repairs (PA.6).
4. **A re-plan is a delta.** Given the outline it already made and the failing evidence, the lead returns only the
   work orders it adds or changes; `on_a_green_suite` (LF.1901) already bounds what a green re-plan may touch.

This is "BB lead plans in parts" from the old plan. WB.5 (plan batching) was rejected as "not supported by the
data"; the data then was small briefs under the target. The trigger here is measured size, and the 12-01 run is the
new evidence. On a small brief nothing changes.

**Suite work, a file at a time in both directions**

5. Writing by file exists. **Repair by file**: one call sequence per test file named by a finding or a failure,
   holding that file, its criteria, its contract lines and its failure output (PA.4's unbuilt half).
6. **Lock-time regression gate** (3.3): no model.

**Test rounds, by failure group**

7. The harness groups failures by test file and first failing step (`graph/first_failure.py` has the step). **One
   triage call per group**, given only that file's failing tests, their output and the product files the trace
   names. Groups run side by side. No call holds the whole suite. Where the evidence is plain (one cause key), no
   model call at all: `MEASURED_ROUND_WHEN_RED` is built for this and has never been measured; the medium brief is
   where it pays.

**Reviews, by work order**

8. Code, security and milestone reviews read **one work order's diff at a time** with that order's criteria and
   contract lines, and return findings as checks. The harness merges. A sprint of six work orders is six small
   calls, side by side, in place of one call that loops.

**Two standing duties given to existing roles**

9. **Interface steward (the architect, between sprints).** After each accepted sprint: one call given the contract
   and the harness's read of what the product actually serves (routes, commands, exports), returning contract lines
   to correct and the limits table of 3.3. Later sprints' suite writers and leads then read the contract, not the
   product's source (PA.12). This is the role for contract and data-limit consistency across sprints.
10. **The verifier at each sprint's end, in a short form**: the brief's behaviours owned by the sprints so far, as
    checks. A wrong turn is found one sprint late, not at release.

**Memory**

11. A fixed budget by role kind, enforced at build time: a reading role's framing (prompt, tools, stack blocks) is
    held to about 20,000 characters so that at least 50,000 are left for evidence; a request that would leave less
    than half its target for memory is split by the rules above or refused at the node with a named reason, never
    sent to loop. This is the 12-01 report's "a stage whose request leaves too little memory is split or given
    less" as a guard.
12. Summaries keep the stage's working files and its work note (PA.2 exists; package 4 of the reading-limits review
    is built and off).

**Outside the roles, and the cheapest of all**

13. **PF.1 (owner action, already in the plan):** two 182K slots in place of four 93K for a medium run. The deep
    review measured no summaries on 182K against one every 3-16 calls on 93K. One medium run on two wide slots
    tests most of this section before any of it is built.
14. A hosted lead and QA lead on a brief past the room (section 4), as the bridge while items 1-8 are built.

### 6.3 Team shape, small against large

| | Small brief (20 criteria or fewer, one sprint) | Large brief |
|---|---|---|
| Design | architect, harness checks | architect, hosted or reviewed once; interface steward between sprints |
| Advice | none or sized (A1) | advisors, sized to the brief |
| Planning | harness one-sprint plan; drafting from the file plan; lead only on a re-plan, as a delta | scrum master; lead as outline plus details |
| Tests | QA writes the suite by file; builders write their own unit tests | the same, repair by file, lock-time regression gate |
| Rounds | harness-measured | harness-measured, triage by failure group |
| Reviews | one code-and-security review, findings as checks | per work order, findings as checks |
| Release | verifier from the brief | verifier at each sprint and at release |

On a small brief the roles that make a model call in sequence fall from about fourteen to about eight.

## 7. What to do, in order, for the earliest launch without losing quality

"Launch" is the owner's 11-18 definition: a private beta on a supported matrix (Python and JavaScript small
services), time budget stated. Against that: hidden scores are there; the open launch risks in this part's lane are
the verdict (4 of 28 not right, silent losses), the spread in time (13 to 217 minutes; the slow quartile is lead and
unit-test loops), and medium briefs.

| Step | Work | Proof before deploy | Runs needed |
|---|---|---|---|
| 1 | Release verifier (3.3); intake assumptions and unproven notes moved out of the verdict's gaps | replay on stored batch workspaces: names the two known silent losses, nothing false on the right verdicts | none to build; confirmed in the next batch |
| 2 | Findings as checks (3.2) in the reviewer schemas; a proven finding blocks, an unproven one is a note | test from the notes-api 1 transcript: the review's finding becomes a failing check and the sprint is not settled | next batch |
| 3 | Prompt and seed corrections 5.3 items 1, 3, 6, 7, 8 | tests for 1 and 3; copy changes need none | none |
| 4 | Unit tests by the builder (5.3 item 2) | plan-check and drafting tests | two runs each of Java, JS, Ruby, tasks-api (the families that paid) |
| 5 | Lead as outline plus details, and delta re-plans, past the room (6.2 items 1-4) | test built from the 168,846-character request: no request sent above target | the medium brief once; small families unchanged by construction |
| 6 | Per-stage model map; then one hybrid arm on Haiku 5.5: architect, QA lead, verifier, third attempt | cost check against the $8 ceiling | owner starts it: two runs of four families, a few dollars in all on Haiku |
| 7 | Ablations A1, A2, A4 in that order, then A3, A5 | each its own two-runs-a-family arm | the largest cost in runs: about 5 arms |
| 8 | Medium: PF.1 slots (owner), lock-time regression gate, limits table, triage by failure group | tests from the 12-01 transcripts | the medium brief |

Steps 1-4 are one bundle and can be built in parallel worktrees (they touch `graph/delivery.py`, the reviewer
modules, `technical_lead.py`/`seed.py`, and `drafting.py`/`work_orders.py`). One Measure batch after it (the last
took about 30 hours for 28 runs) answers whether verdicts are right on all 28 and whether the slow quartile has
gone. That batch is the release-candidate evidence for small briefs. Steps 5 and 8 are the medium-brief effort and
do not block a small-brief launch. Step 7 is efficiency: it should not delay the launch, and each arm is safe to run
after it.

For the owner to decide: (a) the hybrid arm of step 6 and whether Sonnet 5.5 may be tried if Haiku leaves verdicts
where they are; (b) the order and go-ahead of the ablations; (c) PF.1.

## 8. Cross-cutting notes for the other reviewers

- **Measurement:** there is no per-role scoreboard offline. KPI files hold tokens and calls per stage but not
  minutes, findings or their outcomes; PA.13 (the per-role scoreboard) appears unbuilt. Every figure in section 3.1
  had to be taken from one-off audits. A role cannot be ablated or re-tiered on evidence without it.
- **Measurement:** switches that go on together share one arm's numbers (three rows of `docs/measuring.md` are
  identical); about 90 register rows read "needs off runs". The ablations above need single-switch arms.
- **Verdict:** 39% of release gaps are intake assumptions and 10% open design findings; the gap list is not
  readable as a verdict. The verifier's "shown / not shown" split is the fix; the UI part of the review may want
  the two lists shown apart.
- **Reading limits:** packages 2-4 of the 11-30 review (`REREAD_AFTER_A_SUMMARY`, `THINKING_OFF_KEEPS_LOOKING_TOOLS`,
  `FIXERS_HOLD_WHAT_THEY_READ`) are built and unmeasured; the role loops in section 6.1 are partly theirs.
- **Hosted models:** the forced-tool-choice and thinking rules of Sonnet 5.5 and Opus 5.5 (4.3) are a provider-layer
  check, not a roles question.
- **Security:** the operator login is still in tracked `docs/HANDOVER.md` (owner action before any outside user).

## 9. Not verified

- Minutes per role are fitted from tokens, not read from transcripts; shares are good to about a point.
- The medium run's per-stage tokens (no KPI file); its hosted cost in 4.4 is an order-of-magnitude estimate.
- Whether advisors are the source of the edge criteria that pass the quality tests (the risk in A1).
- Whether any later stage reads more of the scrum master's one-sprint output than its goal and criteria list (A2).
- Whether the architect-review precision is better in thorough delivery, where it gates.
- Whether the provider layer already adapts tool choice and thinking for the newest hosted models.
- Verifier cost and precision are a design estimate until the replay of step 1 is run.
- The truth of the batch's individual review findings beyond those the batch report and product reviews followed up.
