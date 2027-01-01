# Owner decisions register

The one place for decisions the owner has made that are still in force: what was decided, whether it is
applied, and, for a deferred one, what starts it. Agents read this before acting on any of these subjects.
Newest group first. When a deferred decision is applied, change its status here in the same commit.
Older owner decisions are in the archive (`docs/ARCHIVE.md`) and the agents' memory notes.
Anything still in force from them belongs here too.

Status words:
- **Applied**: done and live.
- **Deferred**: approved, with its trigger named.
- **Owner action**: only the owner can do it. The harness never changes the owner's models, machine or accounts.
- **Waiting**: blocked on something named.

## 2026-12-19 about 14:55 JST: resume, six at a time

Owner: "resume the runs and continuw with the 6 run at a time testing".

| # | Decision | Status |
|---|---|---|
| 1 | The six paused runs are resumed and six are kept live; this ends the 11:42 pause. | Done about 15:10 JST. |

## 2026-12-19 11:42 JST: pause all the runs

Owner: "pause all the runs".

| # | Decision | Status |
|---|---|---|
| 1 | Every run is paused; none is resumed or started until the owner says. The six-run rule below applies when runs resume. | Paused 11:43 JST. |

## 2026-12-19 09:30 JST: six runs at once

Owner: "note going forward run 6 run simultaneously", and "if needed docker restart wait for the runs to finish
increase the concurrency and then start the 6 runs together".

| # | Decision | Status |
|---|---|---|
| 1 | Six tests run at once (`MAX_CONCURRENT_RUNS=6`; it was 4). A freed slot is refilled at once. | Applied 09:39 JST. |
| 2 | Wait for the live runs to finish before that restart, then start six together. | Done: six started 09:41 JST on 0aedd58c. |
| 3 | The 09:10 "dont start new runs yet" is lifted by this. | Closed. |

## 2026-12-19 08:45 JST: restart the model server when it crashes; watch memory before parallel tests

Owner: "going forward if the ai server crashes restart it using command - /home/arun/aiengine/manage-dp-citron.sh
start, also be mindful of ram usage before starting simultaneous unit tests."

| # | Decision | Status |
|---|---|---|
| 1 | A crashed model server on :2001 is started again with `/home/arun/aiengine/manage-dp-citron.sh start` (`status` shows ready). Only `start`: no stop, restart, or change of its settings. | Applied. |
| 2 | Parallel unit tests are sized to free memory: the suites pick their workers from it and refuse below 12 GB (LF.2286, LF.2287). | Applied. |

## 2026-12-17 (owner: "for all the above open questions go with your recommendations"; Fable review R1-R9)
Context: `reports/reviews/2026-12-16-fable-launch-readiness-review.md` section 3.5. Accepted as recommended.

| # | Decision | Status | Trigger / where it lives |
|---|---|---|---|
| 1 | R1: a real handover fault (a README start line that fails) ships as a named known defect, not a hold. | Applied (LF.2203, deployed 12-16 23:41 JST). | `completion_verdict.py`. |
| 2 | R2: the qualification batch is absolute: no deploy but a harness crash that stops every run, no rig edit, no fix cited as a result; the ten-minute rule never breaks it. | Applied while the batch runs. | `reports/batches/2026-12-17-qualification-batch-1.md`. |
| 3 | R3: a beta at up to 10% silent losses is acceptable for invited users, with "check the edges; here is what was not proven" in the welcome note. | Deferred. | The welcome note, written at go. |
| 4 | R4: if the repeat batch fails only on holds, time or notes (not wrong products), launch to two design partners with the failing kind stated as unsupported. | Deferred. | Review 3.1 stop rule. |
| 5 | R5: launch scope stays as decided 12-02 (small briefs, Python and JavaScript); other stacks "experimental, may not deliver"; red briefs need confirmation. | Applied. | Intake message. |
| 6 | R6: the served model stays unchanged from 12-17 to 12-20; a change restarts the batch. | Owner action. | The owner holds the model. |
| 7 | R7: login rotation (and the login out of tracked docs), a licence, a notification target, the invited users - done by 12-20. | Owner action. | The agents never change the owner's accounts. |
| 8 | R8: after each batch a third of the first-contact briefs are replaced; no fix cites a brief still in the pool. | Deferred. | After batch 1. |
| 9 | R9: first two or three invited users Tuesday 12-22; widen to 5-10 on 12-29 if the beta numbers hold; the alternative of waiting for a clean count has no end date. | Deferred. | Go/no-go 12-20. |
| 10 | The five accepted method changes are C1-C5: gate blocks only on run-backed gaps (built, LF.2264); failed starts counted with intervals; at most five delivery notes shown; a standing failure taxonomy; a first-contact pool with two-directional rig checks. | C1 built; C2-C5 offline builds, deployed after the batch. | The review's section 4. |

## 2026-11-27 (owner: build the model diagnosis design's first three items)
Context: `reports/research/2026-11-27-model-diagnosis-design.md`. Approved: Phase 0 (DX.1-DX.5), DX.6 (speed and
concurrency profile), DX.7 (reasoning dose-response) with the minimal DX.8 replay set it needs, and, in the owner's
words, "if the model supports more parallel request run the diagnosis parallely".

| # | Decision | Status | Trigger / where it lives |
|---|---|---|---|
| 1 | Settings the diagnosis finds are applied behind one switch, `PROFILE_FROM_DIAGNOSIS`, with every field overridable on the settings page; a value the owner set always wins. | Built (LF.1602, LF.1603); live with the bundle's deploy. Compose default **on** (the owner's "switches ON, off on a drastic change": each field is measured by a rule that takes no value whose answers pass less often, and each is overridable) | `models/diagnosis_profile.py`; Settings -> Models -> "Measured settings". `MODEL_SESSION_SCOPE`, set by compose and `.env`, counts as the owner's and wins over the measured scope. |
| 2 | The full calibration tier starts only from the settings page, never by itself. | Built (LF.1603); live with the bundle's deploy | "Full calibration" on Settings -> Models (`POST /api/settings/model/steering/diagnose {"full": true}`); runs and `loop.sh diagnose` use the quick tier only. |
| 3 | Only benchmark runs' transcripts may become probes - never the owner's own runs, never hidden tests. | Built (LF.1603) | `scripts/loop/replay_set_build.py` reads only runs scored against their family's own brief (`data/bench`); `replay_set.leaks` refuses a run id, a host path or a hidden test's line, and the suite checks the shipped set. |
| 4 | The model under test is diagnosed again after the first step (Phase 0), before runs resume. | Waiting | The main session does it once Phase 0 is deployed. |
| 5 | The diagnosis runs its independent requests side by side, up to what the server really serves at once, never above it. | Built (LF.1601); live with the bundle's deploy | `models/diagnosis_pool.py`: the slots less live runs' calls in flight; a hosted model 2 at once and `DIAGNOSIS_MAX_COST_USD`. |

## 2026-11-18 (owner, about 16:25 JST: "implement all the improvement plans as per the recent review findings")
Context: [Harness Deep Review 2026-11-18](https://claude.ai/artifact/9nhWdxAtiiatDkDiLR5Wwx), its plan (Phases 0-3) and
its six decisions. Read as approving the plan and decisions 1, 2, 3 and 5; 4 and 6 spend money or are owner actions.

| # | Decision | Status | Trigger / where it lives |
|---|---|---|---|
| 1 | Pause the language sweep and the release-candidate count; work the review's Phases 1 and 2 instead. | Applied | Resumes when Phase 1 items 1.7 and 1.8 (language rows, golden examples) are built. |
| 2 | Frozen-version measuring: no deploys into a live run except for a bug that changes its outcome; fixes ship at run boundaries in bundles. Supersedes the 2026-11-05 "deploy each verified fix at once" rule. | Applied | `AGENTS.md` mid-run deploy rule narrowed to outcome-changing bugs. |
| 3 | Roles are removed or merged only after a measured ablation shows no score change, one at a time. Owner features (role injection, parallel/linear toggle, sprint summary, work orders, templates, Sprint Record) are not touched. | Applied | Review item 2.8. |
| 4 | One small hosted-model test (architect contract and stuck-defect escalation on a stronger model). | **Approved 2026-11-18 ~21:20 JST: Anthropic, Claude Haiku 5.5 (`claude-haiku-5-5`), $30 of credit.** Waiting on the owner to enter the key and the judgement model in Settings (admin only; the harness has no Anthropic key configured). Ceiling $8 per run (LF.1107). | Owner enters the key; then hybrid runs (judgement on Haiku, build local), then full-Haiku runs, until about $25 is spent. |
| 5 | "Launch" means a private, self-hosted, single-tenant beta for 5-10 invited users on a supported matrix (Python and JavaScript small services; other stacks experimental), with the time budget stated. | Applied | Review item 3.7 (supported matrix at intake). |
| 6 | Move the operator login out of tracked `docs/HANDOVER.md` and rotate it before any outside user. | **Owner action** for the rotation; the move is done with it. | Before the first outside user. |

## 2026-11-17 (owner, about 10:00 JST: build the rest in parallel, behind switches, measured on the runs already made)
"complete the partly done and pending items in parallel ... can we use past run as without measurement so that we dont
waste time on running it again, do the development behind switch do the measured runs if find any drastic changes we can
turn off the switch and measure to verify ... complete this product as efficiently and quickly as possible".
- Applied: the remaining launch-review items are built in parallel (one worktree each), new behaviour behind a switch;
  the scored runs already made are the baseline - no new "off" runs first.
- Applied: the 10 built-but-off switches are ON from 11-17 (`EXPERIMENTS_ON`), with NEAR_GREEN_REPLANNED_ONCE; each new
  switch goes on when deployed.
- The rule for "drastic": a run a switch fired in loses a hidden test, or takes 1.5x its family's 5-run active minutes
  (the KPI check already flags 1.5x). Then that switch, or its group when firing is not recorded, goes off and the next
  run of that family verifies. Caveat kept: switches on together are told apart by their firing signals (M10: most
  have none yet), so firing signals are added as each switch is touched.
- Waiting on the owner: LR.44 (hosted-model runs cost money; needs an explicit yes, provider and budget).

## 2026-11-10 (owner, about 21:30 JST: "go ahead with the recommendations")

Context: [backing-services plan](backing-services-plan.md) §7 and the
[owner summary doc](https://claude.ai/artifact/Fo6uKW8ZE1swhpHf6zrrjU).

| # | Decision | Status | Trigger / where it lives |
|---|---|---|---|
| 1 | **Launch first.** The backing-services broker phases (E, F, G) come after the release candidate; Phases A to D can be built alongside. | Applied: launch plan in `docs/STATE.md` | Launch order: Measure batch, Fix batch (LF.801 onward), learning runs, then the release candidate (three clean runs per family). |
| 2 | **Cancel the owner's paused run `run-038f45bb`** ("low brief", admin, paused 11:33 awaiting approval). | **Waiting.** The agent's cancel was refused by the session's permission check, because it is the owner's run. | The owner cancels it from the run page, or allows the agent to. Until then the loop leaves it alone. |
| 3 | **Use a higher-bit build of Qwen3.6-35B-A3B on :1234.** Today it is IQ4_XS (4-bit), and the readiness check advises a higher-bit build. Match :8888's build so the two ports compare. | **Owner action. 2026-11-11 22:48 JST: the owner loaded `qwen3.6-35b-a3b-mtp@iq4_nl` on :1234** (IQ4_NL, the owner's choice to match :8888); the readiness check reports it as 4-bit and still advises a higher-bit build. | The harness maps a run pinned to the old name onto the new build. A higher-bit build stays open if the owner wants it. |
| 4 | **Product command execution stays opt-in** on a fresh install (`ALLOW_COMMAND_EXECUTION=false` by default). | Applied: documented in `docs/PRODUCT.md` §11 "First-time setup" | None. A10 is closed with no code change. |
| 5 | **`net-floor` sidecar with NET_ADMIN.** A one-shot container in the worker's network namespace that applies egress rules by user id. Product code can then reach neither the harness's services nor :8888/:1234. The worker gains no capability. | Deferred, approved | Built as plan item A8, after the A8 spike and after A7 (a user id per run). |
| 6 | **E1 spike:** throwaway service containers, including Keycloak, and the worker joining a test network between runs. | Deferred, approved | First step of Phase E. Run between runs only, never during a Measure batch. |
| 7 | **Docker socket mounted into a socket proxy, with a harness broker starting service containers through it.** A broker bug could affect any container on Docker Desktop, and the plan says so. | Deferred, approved **only after #5 and A7 are live** | Phase E. Product code, agents and graders never get a socket. |
| 8 | **Docker Desktop VM memory from 3.8 GiB to 8 GiB.** At 3.8 GiB only small services fit; Keycloak, Kafka, RabbitMQ, OpenSearch, MongoDB and MySQL stay at "your own instance or an adapter". | **Applied by the owner 2026-11-11 10:04 JST: 16 GiB** (`docker info` reads 15.9 GiB, 8 CPUs), more than the 8 GiB asked. | Phase E's medium services (Keycloak, Kafka, RabbitMQ, OpenSearch, MongoDB, MySQL) now fit; still built only after the release candidate (#1). |
| 9 | **Image pulls:** a 15 GB quota and a nightly pre-pull of pinned service images. | Deferred, approved. **Waiting** on the owner naming which Docker Hub login the pre-pull uses. The loop's operator account is not a Docker Hub account. | Phase B0 served mode, D, E. Until the owner names a login, pulls are anonymous and rate-limited. |
| 10 | **Licence-class opt-ins** (SSPL, BUSL, RSAL, Redpanda BSL: MongoDB, Redpanda, Redis 7.4 to 7.8 and the like). | Decided: **off** | Switched on only from the owner's settings page, and only when a product brief needs one. Until then such a service resolves to the owner's own instance or an adapter, plus a release gap. |
| 11 | **Real scoped cloud credentials** (Amazon S3, Azure, GCS, Atlas, an identity provider) for testing products against external services. | Decided: **not now** | The owner adds them through Connections (Phase C) when wanted. Any cloud cost is the owner's. |
| 12 | **`files-api` and `jobs-api` become Measure families**, not gate families yet. | Deferred, approved | Phase B0. Register them in `docs/measuring.md`; gate membership is decided later. |
| 13 | **The harness's own Redis image:** keep `redis:7-alpine` (password-protected since LF.790) until after launch, then move to Valkey (BSD, drop-in). | Deferred, approved | After the release candidate, at a run boundary: flush the queue, change the image and the healthcheck, then run the readiness check. |

**Also decided by the agent and accepted by the owner:**
- The service catalogue lives in `src/app/stacks/services/` as data (a "service pack"). Model-facing wording stays in `src/app/plugins/seed.py`, per AGENTS.md.
- No fix is deployed into a running Measure batch; fixes found are built, committed and held for the Fix batch.

## Measure batch of 2026-11-30 (owner, 21:00 JST: "yes")

The harness is frozen at `18602eb` (LF.1503-1863). Two runs for each small-brief family: web-todo-react, notes-api,
notes-api-csharp, -go, -hono, -java, -js, -php, -ruby, -rust, wordstats-cli, textkit-lib, fullstack-bookmarks and
tasks-api (28 runs). No deploy goes into a batch run; only a fault that changes a result is acted on, the rest is
filed for a Fix batch. Judged by hidden tests, the brief's edges and whether each verdict was right. If all deliver
correctly, small briefs are a release candidate; medium briefs then get their own effort, starting with the reading
limits. The owner also had the fixes deployed once into their live medium run before the freeze.

## Medium-brief review gates (owner, 2026-12-01 about 10:00 JST)

"When testing medium brief in future, if it is waiting for human review, provide the appropriate review; don't keep it
waiting for my decision." The agent reads the open findings and the files they name, then approves or requests changes
on the merits with the operator login, and reports the decision. This replaces "escalation gates are the owner's
decision" for medium-brief test runs only. At the same time the owner accepted keeping the Measure batch of 11-30
frozen: both rounds finish on `18602eb`, the committed fixes (LF.1876-1886) are applied afterwards and only the
families that failed or got a wrong verdict are run again.

## Launch plan (owner, 2026-12-02 about 23:00 JST: "I will go with your recommendation")

The owner accepted the recommendations in `reports/reviews/2026-12-02-launch-plan.md`: launch **small briefs on the
supported Python and JavaScript stacks first** (a private, self-hosted, single-tenant beta for 5-10 users), target first
invited users **Thu 12-10, or Tue 12-15 if one more fix round is needed**; medium and large briefs are **off the
critical path** and the **failed medium run (run-9e390449) stays stopped** until after launch; freeze and tag 12-04,
release-candidate batch 12-05 to 12-07, decide 12-08. The Phase 0 blockers are built by the agent. Items that need the
owner and had no single recommendation stay open: the licence, where gate notifications go, rotating the operator login
that is in tracked `docs/HANDOVER.md`, the hosted judgement arm, and the larger model-server slots.

**L6 and the 11-25 thorough-delivery rule (agent note, 12-02).** The launch plan the owner accepted says a blocking
review finding keeps blocking only while a check confirms it (L6, LF.1963-1970). That narrows the owner's 11-25 rule that
thorough delivery resolves every blocking, major, critical or high finding first: a finding with no check that the writers
do not fix in one round now becomes a recorded note ("Review note, not confirmed" in the release gaps), not a wait for a
person. It is always on (a quality change that removes false blocks: four false blocking findings on the medium run, the
contradiction check false 31 of 31). The owner can revert it by asking.

## Earlier decisions still shaping the loop (pointers)

- **Measure/Fix:** a Measure batch runs on one frozen harness, two runs per family, scored by hidden tests only; bugs found are filed for the Fix batch (owner 2026-10-21; AGENTS.md).
- **The model is the owner's.** Run `loop.sh ready` before every run, and never load or change a model. Default settings may be changed to keep testing (owner 2026-11-09).
- **Switch policy:** bug fixes and quality changes are always on, with no switch. Only optional, non-quality improvements go behind switches, and they are measured (owner 2026-11-05).
- **Docker Desktop:** the agent may restart Docker Desktop when deploys hang, after pausing runs (owner 2026-11-09).
- **Never commit the owner's uncommitted `docker-compose.yml` edit** (the `127.0.0.1:5433:5432` db port). A pre-commit guard enforces this (LF.789; run `scripts/loop/install_hooks.sh` once per clone).

## 2026-11-23/24 (scale review)

- **Web tools on for every run** and measured from there; the medium and high briefs are not counted in the measuring (owner 2026-11-23, LF.1234).
- **Deep review of medium-brief failures approved to build** (owner 2026-11-24): `reports/audits/2026-11-24-why-medium-briefs-fail.md`, bundles 1-3.
- **Per-sprint locking of the acceptance suite: build it** (owner 2026-11-24 10:1x JST). The criteria and the interface contract are fixed up
  front; each sprint's tests are written and locked by QA at that sprint's start, against the running product of the earlier sprints; a sprint's
  gate runs only due tests (its own and the earlier, locked ones); the whole suite runs at release. A one-sprint product is unchanged.
- **Rerun the medium brief once bundles 1 and 2 are deployed** (owner 2026-11-24): the same brief (`brief_medium.md`), as the proof of the scale work.
- **Model split** (owner 2026-11-26, replaces 11-24): Sonnet for routine run audits and chat; Opus for code builds; Fable for research, review and planning.

## 2026-12-03 (release-candidate batch)

- **Pause `rc-rc1` after its two live runs** (owner 2026-12-03 ~14:00 JST, "go with your recommendation"): `rc-rc1` already holds two silent losses.
  Start no further RC run; let the live ones finish and score them; merge the fixes (shared-store tests, proven-unpassable repair, input-validity
  cases), run both suites, deploy, tag a new release candidate and restart the batch.

## 2026-12-04 (external review follow-up)

Owner, 12-04 ~11:30 JST, "go with the recommendations" (`reports/reviews/2026-12-04-external-review-verification.md`):
- **Failing unit tests beside a locked suite that passes in full** may become `delivered_with_known_defects` (naming the failing tests) instead of a refusal,
  but only once `rc-rc4` shows the false-alarm fixes of 12-04 are not enough. Until then the verdict is unchanged.
- **A brief the fit check calls too large (red)** needs the user's explicit confirmation before a run starts (not a block, not a bare warning). A brief
  written as plain prose must be sized properly too.
- Rejected: a hard per-run call/token ceiling, forcing one model slot or a session scope, reviewer-attached checks as the false-alarm fix.

## 2026-12-07 - qwen4 is the new baseline

Owner: "use qwen4 as the new baseline". The endpoint (:4001/olla) serves `qwen4-35b-a3b`; learning and RC runs pin `PIN_MODEL_NAME=qwen4-35b-a3b` from now on. Earlier qwen3.6 results stay as history; the rc-rc9 count restarts on qwen4 (a run on another model does not count). The new model gets its diagnosis before it is trusted for tuning.

## 2026-12-07 - fixer review: items 1-3 go ahead

Owner: "go ahead with items 1-3" (reports/research/2026-12-07-fixer-internal-review.md, section 5).
1. `FIX_ORDER_CRITERIA_FIRST` is on by default (compose and its declaration); deployed at the next run boundary, with the item-2 tooling.
2. The fixer is made measurable (per-visit KPI key, effects lines, firing signals for `SURRENDER_TO_REWRITE` and `KEPT_FIX_CANDIDATES`); tooling only, no fixer behaviour changes.
3. `THIRD_ATTEMPT_NEEDS_SOMETHING_NEW` arm: the next four qwen4 small-family runs start two with `SWITCHES_ON="THIRD_ATTEMPT_NEEDS_SOMETHING_NEW"` and two without (per-run switch, no deploy); judged on fix minutes and false-alarm verdicts, not fix yield. The verdict change, the spec-contradiction step, the Node/page edge-probe runner and the vitest setup-proof fix stay open for the owner.

## 2026-12-09 (owner, ~09:45 JST: "go with your recommendations, I will be hands off")
Accepted, in force until the owner says otherwise:
1. **Reclassification cap:** measure `CONTESTED_TESTS_CONFIRMED` as an on-arm (`SWITCHES_ON`, per run, no deploy) on tasks-api and textkit-lib; judged on locked tests left failing and fix minutes. Turn it on for good only if it loses no hidden score.
2. **Preview:** second container-mode trial at the first gap between measured batches (one slot, worker to `docker-compose.sandbox.yml`, then back to `in-container`); report under `reports/audits/`.
3. **Docker.raw (507 GB):** compact only if `/home` free space falls under 150 GB (needs Docker stopped, between runs).
4. **Older open questions** (spec-contradiction step, edge-probe runner for Node/page stacks, `${DATA_DIR:-data}` start file, reading-list scope, leftover-test-data verdict): my recommendation in each report applies; launch date and beta scope stay the owner's.

## 2026-12-09 (owner, ~10:30 JST: "go with your recommendations, also make sure to implement the review findings from both reviews")
Both Fable reviews are to be implemented in full: `reports/reviews/2026-12-09-fable-product-and-route-review.md` (small products; items 1-12) and `reports/reviews/2026-12-09-fable-medium-run-review.md` (medium run; items 1-10). My recommendations apply: items marked "adopt now" are built always-on (bug-fix and quality changes carry no switch); items marked "needs measuring" are built behind a switch, off in code, and measured through `docs/measuring.md`. Build waves: (1) six parallel builders, one worktree each; (2) merge, both suites, deploy at a run boundary; (3) the rest. The failed medium run-9e390449 stays stopped; no medium run starts without the owner's word (the cheapest no-model experiment in the medium review may be run on a copy).

## 2026-12-09 ~13:45 JST - go with your recommendations on the review gaps
Owner: "go with your recommendations on the gaps". Taken as: (1) `GATING_FINDING_HOLDS_RELEASE` (review item S6, ranked adopt-now) is ON by default, as the 12-09 rule says adopt-now is always on (code default and compose); (2) a wave-3 builder closes the code gaps (a locked rate-limit-expecting test refused at the lock, gate findings the brief does not name declined by the harness, awkward data in the edge probe, a mechanical skeleton-contents check, a named database with no driver in the dependency file); (3) the cheap no-model experiment on a copy of the failed medium workspace is run (the failed run itself is never touched); (4) the measure-first items stay off until measured: `CONTESTED_TESTS_CONFIRMED`, `FEWER_OVERLAPPING_CRITERIA`, `CROSS_CUTTING_CRITERIA_BY_SPRINT`, `AWKWARD_DATA_IN_THE_SUITE`, `SPECIFICATION_SIZED_TO_THE_BRIEF`, `UNIT_TESTS_BESIDE_THE_SUITE`, `DELETION_PASS_AT_RELEASE`, `FLAT_MEASUREMENTS_END_THE_SPRINT`, `MEDIUM_BRIEF_AS_CHAINED_PARTS`. Deploy of LF.2128/2129 (and S6 on) after both suites are green and csvsum-cli 4 has finished (owner 13:37); then two new runs.


## 2026-12-10 ~02:45 JST - "on each open item go ahead with your best suggestion; I will be hands off mostly"
Taken as the owner handing every open item to my judgement (decisions recorded here, each reversible by the owner):
1. **Launch date and beta scope.** Scope stays as decision 5 (private, self-hosted, single-tenant beta, 5-10 invited users; Python and JavaScript small services supported, other stacks experimental, time budget stated). Date: **Tue 12-15** (not today): today's own runs found and fixed four real faults, so one more fix round was needed, which is the launch plan's stated condition. Go/no-go at 12-14 evening on the count below.
2. **Freeze for the count.** From 12-10 02:40 JST the small-brief harness is frozen at 9711c68; a deploy only for a bug that changes a run's outcome (marks the run mixed, the count restarts for that family). The count: every core family (tasks-api, notes-api-js, notes-api, textkit-lib, shortlinks-api, csvsum-cli, wordstats-cli, fullstack-bookmarks-py) has 3 counting runs on one frozen version, hidden tests all passing, no false alarm and no not-deliverable. Two slots, back to back, no per-run switches (they would contaminate the count). About 16 hours of runs.
3. **Build while frozen, deploy after.** The three filed medium-copy items (suite-repair and dispute path at medium size, the catch-all page route taking `/docs` and `/openapi.json`, the Tasks list region) and the revert-rule finding from wordstats-cli are built on branches by builders, merged and suite-tested, then held until after launch (or an earlier boundary if the count is already met).
4. **Measure-first switches** (`CONTESTED_TESTS_CONFIRMED` and the other eight in `docs/measuring.md`) are measured after the launch count, as per-run on-arms, not during it.
5. **Medium-brief runs and the chained-parts proxy run** wait until after launch (as the launch plan said); the failed medium run stays stopped.
6. **Preview second trial** at the first gap after the count; **Docker.raw compaction** only under 150 GB free (376 GB free now); **reading-list scope, leftover-test-data verdict and the other older questions:** the recommendation in each report applies.

## 2026-12-10 ~08:50 JST - break the freeze with one bundle (my judgement, delegated 12-10)

Nine finished runs on 9711c68 gave three false alarms (notes-api twice, csvsum-cli once; every hidden test passed) and one run that lost two hidden tests to a specification ruling (wordstats-cli). A frozen harness that loses about a third of its runs to verdict faults cannot reach three clean runs per family before the 12-14 go/no-go. Decision: when both live runs (textkit-lib, wordstats-cli) finish, with no new starts meanwhile, ship LF.2142-2149 in one `ship-live` bundle, run `verify_packs` on the packs LF.2143 changed, and restart the clean-run count on the new version. Reversible: the owner may restore the freeze by saying so before the deploy.

## 2026-12-10 ~22:30 JST - Fable deep review taken (my judgement, delegated 12-10)
- textkit-lib 2 (run-bd277390) shipped a foreign `tasks_api/` service and `start.sh` with all hidden tests passing: not counted; textkit-lib gets a third run (count 15 of 24).
- Held-out batch of 8 (expenses-api x2, reading-list x2, web-todo, notes-api-hono, two fresh prose briefs; pass 7 of 8) is the go/no-go for 12-15, run after the count on the deployed harness.
- Items B1-B10 of `reports/reviews/2026-12-10-fable-deep-review.md` are built now (bug fixes without a switch), held, and deployed together at the count's end; measure-first items stay off until after launch.

## 2026-12-11 ~23:45 JST - LF.2187 merged always on (my judgement, delegated 12-10)

The run-wide cap on rulings by the lead's judgement alone no longer defers a never-repaired wrong test: it is sent for repair once (the repair must keep every check, is re-reviewed and locked, and the release lists it). Five measured runs lost a criterion or hours to the cap while the product was right. No switch (switch policy: a quality fix is on). Watch after deploy: hidden-test false acceptances in runs with more than two reclassified causes; if one appears, put the old cap back behind a switch.

## 2026-12-12 ~17:55 JST - Periodic deep Fable review, and a root-cause review (owner instruction)

The owner asked for (1) a deep Fable review from all aspects, repeated periodically, on how the harness can improve overall for language- and framework-agnostic development, and (2) a Fable review of what is going wrong: two months of continuous testing and the product is still not mature.
- Root-cause review launched 12-12 17:55 JST; report: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`. Each recommendation is judged on its merits before anything is built.
- Periodic review: a recurring job (every 4 days, about 04:50 JST; skipped if a Fable review under 3 days old exists) launches a read-only Fable review, then I judge, build the accepted items, deploy at a stage boundary and report. The hosted-model permission covers only this review. The job lives in the session and expires after 30 days, so it is recreated at the next session start.

## 2026-12-12 ~18:30 JST - Fable root-cause review: what I adopt now (my judgement, owner hands-off) and what waits for the owner

Report: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`. Its verdict: full hidden marks have been flat (86-93%) for five weeks, 89 of 99 not-deliverable runs passed every hidden test, the release verdict stopped 10 of 21 runs that lost a hidden test, `src/` more than doubled to about 249,000 lines at a flat score, December's 215 runs spread over 46 harness versions, and about 40% of recent fixes repair the harness's own false alarms.
Adopted now (operating rules; they follow the 11-18 frozen-version rule):
- A fault is fixed when it has occurred in two runs of two families, or stops a run; everything else is filed (S2).
- No deploy into a live run except for a harness crash; bundles ship at a batch boundary (S3). Mixed runs do not count as measurements.
- Held-out means never fixed against; a held-out fault is reproduced on a development family or stored workspace first (S5, C4). Launch evidence cites first-contact runs only.
- A review's accepted items are at most five, each with a number that must move (S7).
- Built now, offline (no deploy): the weekly scorecard with `started_at`/`harness_sha`/`model` on each record (T2), a gate replay corpus over stored runs (T1), the stack-token ratchet guard and failing-direction pack conformance checks (T4 start).
- Review cadence: weekly scorecard, Fable deep review every 4 weeks (not every 4 days).
Waits for the owner: simplifying the release gate to default-allow with four blockers (C1/C2); a stronger model on the judgement stages (C8, hosted); the effect on the 12-15 launch scope.

## 2026-12-13 ~15:20 JST - Answers on the root-cause review, and how long to wait (owner)

- Release gate: rebuild as default-allow with four blockers, **evidence first** (replay the stored runs; demote a check only where it shows no precision above the base rate).
- Loop shape: **frozen weekly batch from the next batch**; fixes are built between batches and shipped together at the boundary.
- Stronger hosted model on the judgement stages: **not now**.
- "Don't wait for my decision for more than 10 mins go with the recommendation." Not applied to destructive or hard-to-reverse actions, paid hosted use, or work the owner reserved for their own word.
- **2026-12-17 14:00 JST (owner):** resume the owner's hosted medium run (run-cbe97dcc, failed 13:37 on a `tool_choice must be auto or none` refusal, $67.40 of the $95 credit spent) after Qualification batch 1 finishes: merge branch `fix-forced-tool-choice-wording`, both suites, deploy at a gap, then resume it; start no second hosted run.
- **2026-12-17 14:45 JST (owner):** add the prompt-cache fix to the post-batch bundle, for hosted models AND local models: hosted Anthropic gets `cache_control` on the stable prefix; OpenAI-compatible hosts get `prompt_cache_key`; local servers get the same conversation naming sent as a cache key/conversation id besides the existing `X-Olla-Session-ID`. Built on a branch now, merged, suited and deployed with the tool-choice fix after Qualification batch 1.
- **2026-12-17 18:40 JST (owner):** `MAX_CONCURRENT_RUNS` raised from 2 to 4 (`.env`, worker and app recreated; the Celery pool is already 6). Paused rows 17 and 18 of Qualification batch 1 stay paused until the owner says to resume.
- **2026-12-17 19:00 JST (owner):** run 4 runs in parallel instead of 2 (supersedes "at most 2 runs live"); the Qualification batch keeps four live and starts the next queue row when a slot frees; below ~12 GB available memory nothing new starts.
- **2026-12-17 22:40 JST (owner):** resume the hosted medium run run-cbe97dcc on the hosted Sonnet model and see whether the product can complete; time chosen by me (the owner delegated). Plan: the resumed run went to the local model, so first find why and fix it (branch `hosted-run-keeps-its-model`, with `fix-forced-tool-choice-wording` and `prompt-cache-fix`), deploy at the gap after Qualification batch 1, then resume it with the verified procedure while the model server is otherwise idle. Credit left $27.60 of $95; the run parks at the $95 ceiling.
- **2026-12-17 23:00 JST (finding, for the owner):** the hosted medium run was unpinned from the UI (account `admin`) at 13:36:49 JST, one click on the run-list pin switch with no confirmation, and so followed the settings to the local model; that, not a hosted error, started its failure. Resume plan for run-cbe97dcc on the hosted Sonnet after the batch: deploy `hosted-run-keeps-its-model` (bd8c0554) with the other two fix branches; then `PIN_URL=https://api.anthropic.com PIN_MODEL_NAME=claude-sonnet-5 loop.sh pin on <run>`, check `model_last`, rewind to the stage before 13:36 JST (`loop.sh rewind --list`), resume. Until then nobody should resume it (it would run on the local model) and nobody should use its pin switch.

## 2026-12-18 10:55 JST: let the current runs complete, start no new runs

Owner: "let the current runs complete dont start new runs." Applies from now: the repeat batch's remaining run (row 6 roombook-api second pass) is left to finish and row 2 is scored; I start no run of any kind (no learning run, no medium run, no repeat) until the owner says so. Scoring, ledger, reports and fixes continue.

## 2026-12-18 11:15 JST: no cache fixes yet; the inference engine will be replaced

Owner: the two GPUs currently serve independently behind a single API with no caching mechanism; the owner will change the inference engine to one with caching support, so nothing related to cache is to be fixed yet. Applied: LF.2275 (stable local `prompt_cache_key`) is held on branch `cache-key-fix-held` (db67c9a3), not merged, not pushed, not deployed; the LF.2269 hints stay as deployed (4b4a6c9d) and are not touched. Re-decide after the new engine is in (re-measure the key behaviour on it first; the measured 0 of 6 / 4 of 6 / 6 of 6 hit rates were on the old engine).

## 2026-12-18 12:10 JST: merge and deploy the cache fix now; continue with four-run testing

Owner (after the new inference engine was in at :2001, where a fresh `prompt_cache_key` per request still read 0 of 4 from the cache, a stable key or none 4 of 4): "yes merge the cache fix and deploy it as this doesn't affect the harness function, deploy it now and continue with 4 run testing." Supersedes the 11:15 hold. LF.2275 merged; deployed with the paused repeat row 6 revived by the restart (that run is then `mixed_versions`); four runs then live on the new engine.

## 2026-12-22 10:20 JST: the harness stays inference-engine agnostic

Owner, about the serving-efficiency bundle (LF.2326-LF.2331): "i want this to be inference engine agnostic ... i dont want my harness to be fixed to a single inference engine." In force: no engine is named or special-cased in code or tests; capacity (slots, per-slot window, budget enforcement) is read from what the server says, from the harness's own diagnosis, or from an operator-declared setting when the server publishes nothing; a server-reported value wins; hosted APIs are not touched by a declaration; changes to what a model reads stay behind default-off switches.

## 2026-12-22 17:50 JST: build the combined plan, then freeze for a week of testing; switches stay until release

Owner, after the Fable quality-plateau review (`reports/reviews/2026-12-22-fable-quality-plateau-review.md`): a deep review of
the whole harness and a landscape research run, combined with every earlier recommendation into one plan, shown to the
owner. "After the recommendations are built I will freeze the harness for testing a week." "Keep the switch for now; I
will decide it when I officially release the product." In force: build the combined plan's items; then one frozen
harness version for a week of testing (no deploys into it, except a bug that changes a run's outcome); the 91 unmeasured
switches are not removed before the official release, when the owner decides them. Until the freeze, verified fixes
still deploy as before. LF.2338 stays on for every new run (`SWITCHES_ON`).

## 2026-12-22 23:35 JST: start the shakedown; sealed command containers stay on for the frozen week if they pass
Owner: "yes start the shakedown, keep sealed containers on if they pass". The shakedown runs arms A, C and D (and
`SPECIFICATION_SIZED_TO_THE_BRIEF`) on live runs and switches product commands into containers of their own (U2,
`SANDBOX_EXECUTION_MODE=container` behind the broker). If the shakedown passes (no run broken by the switches or the
containers, `verify_packs` green, the escape check HELD), U2 stays on for the whole frozen week and the version at its end
is frozen. Arm B (brief-only examples) failed its replay gate and is not an arm.

## 2026-12-23 11:40-11:50 JST: the capability lane starts now; ten runs at once
Owner: "start the medium run immediately", "make sure that we can run up to 10 runs concurrently", "yes go to ten runs".
In force: the frozen week runs ten at once, nine from the arm queue and one in the capability lane (medium-1 and
medium-2 in turn, `MEDIUM_BRIEF_AS_CHAINED_PARTS` on and off in turn), in place of the plan's five plus one.
`MAX_CONCURRENT_RUNS=10` and `CELERY_CONCURRENCY=10` in `.env`, applied on the same image (57de4b64, so not a mixed
version). The model server reports 8 slots, so calls queue at times; runs before the change are a separate block for
the minutes measures. Memory is watched against the 12 GB floor.

## 2026-12-24 09:40 JST: the capability lane stops alternating chained parts
Owner: "go with you recommendation". In force: the capability lane keeps one slot and runs medium-1 and medium-2 in
turn, each with `MEDIUM_BRIEF_AS_CHAINED_PARTS` off (`SWITCHES_OFF`, `RUN_NAME="CAP <rig> whole"`), because the switch
cannot fire on either brief (plan §3.00 item 21) and the on/off comparison measured nothing. The live medium-1
chained-on run finishes and counts as a whole-brief medium-1 result; medium-2 is next. Item 21 is built after the week.

## 2026-12-29 16:20 JST: fewer runs while host memory dips; the worker restarts after the capability run (my recommendation, no answer in 10 minutes)
Asked from 11:10 JST (run count) and 15:15 JST (worker restart); taken under the owner's 12-13 rule. Since the model
server's restart its resident memory swings 34-82 GB (about 31 GB before), and host free memory fell near or below
12 GB seven times by 16:13 (lowest 9.8 GB). In force: no run is added beyond those the worker executes; the RAM guard
pauses the newest executing queue run below 12 GB and paused runs are resumed only after memory holds. The worker's
new pool processes hang at start (plan §3.00 item 59), so its working pool shrinks as runs finish (four at 16:16);
once the capability run ends, the live runs are paused at a stage boundary, the worker container alone is restarted,
and they are resumed. The owner can overrule either at any time.

## 2026-12-29 22:45 JST: a Fable deep review from all angles once the frozen week's runs are done
Owner: "after all the scheduled runs completed for the frozen run do a deep review from all angles using the fable
model". In force: no new queue run starts after about 06:00 JST 12-30 and no new capability run after CAP medium-2;
when the last live run is scored and reviewed, Fable agents review the week from every angle (the arm verdicts with
LF.2338 and U2, silent losses and false acceptances, the medium brief, time and efficiency, stage design,
infrastructure, agnosticism) into `reports/reviews/2026-12-30-fable-frozen-week-review.md`, before the after-week fix
batch starts. The 16:20 entry's worker restart was done by the 18:47 deploy, and six runs have been live since.

## 2026-12-30 09:10 JST: after the frozen-week review, the arm settings and the fix batch (my recommendation, no answer in 10 minutes)
Asked about 08:05 JST; taken under the owner's 12-13 rule from `reports/reviews/2026-12-30-fable-frozen-week-review.md`
section 5. In force: arm D (`UNIT_TESTS_RUN_WHEN_WRITTEN`) becomes built in with no switch; arm E
(`SPECIFICATION_SIZED_TO_THE_BRIEF`) is on by default and keeps its switch; arm A (`LOCKED_SUITE_STRENGTHENED_BEFORE_LOCK`)
is off by default, switch kept, measured only on change-request chain pairs; arm C (`FINDINGS_CLOSE_ON_A_FAILING_CHECK`)
is off and is reworked as two switches; medium briefs run whole and the chained-parts comparison ends; "frozen" means
the first queue line starts after the last planned deploy and any deploy ends the Measure run. The after-week fix
batch is the review's section 6, built in parallel, the sure items first. **Still the owner's, not taken:** making
LF.2338 an arm (it reverses the owner's 12-22 "on for every run"); how many runs at once in the next Measure run (four
recommended, the owner set six); the backup key and how long checkpoints are kept. No run starts until the owner asks.

## 2026-12-30 11:50 JST: the next Measure run (owner: "ok with your recommendation")
In force: LF.2338 (`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`) becomes an arm of the next queue, crossed with
`FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`, and is no longer kept on for every run (this replaces the 12-22 rule);
four runs at once (three from the queue, one capability lane); the offline replays of review items 3 and 7 on the
owner's model are allowed. The Measure run is on one SHA: its first queue line starts after the last planned deploy and
any deploy ends it. The owner asked to keep the chained-parts approach: the cut is being made able to fire (plan 3.00
item 21) before the run starts, so the capability lane can compare chained and whole. Still the owner's: the backup key
and how long a scored run's checkpoints are kept.

## 2026-12-30 12:05 JST: six runs at once; the chained fix first
Owner: "yes wait for the chained fix, then start, also increase the run count to 6, 5 from queue and 1 medium, or if
you need more data on medium runs make it 4 from queue and 2 medium". In force: the Measure run starts once the
chained-parts fix is deployed; six runs at once, four from the queue and two capability lanes (a chained-against-whole
comparison on two medium briefs needs more medium runs than one lane gives in a week). The new queue
(`reports/arms/arm-queue.json`, 156 lines: 39 families x 4, LF.2338 crossed with `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`,
seed 2) replaces the frozen week's, kept as `reports/arms/2026-12-23-frozen-week-arm-queue.json`. This replaces the
11:50 entry's "four runs at once".

## 2027-01-01 12:15 JST: the cache changes wait for the Fix batch (owner: "keep measuring, deploy the cache changes with the fix batch")

Measure run 2 continues on 5c8656ca to its end. The owner's prompt-cache changes, LF.2456-LF.2459
(`claude/stable-prompt-order`) and LF.2460-LF.2462 (`claude/longer-shared-history`; LF.2461 behind
`OLD_MESSAGES_FOLDED_WHEN_NEEDED`, off until measured), are already merged on the branch. They deploy with the Fix batch,
after a full suite on the combined code, not before.

## 2027-01-01 12:18 JST: more memory for the Docker VM, eight runs at once, owner hands off

Owner: "add that memory to the docker and restart also increase the run to 8", then "i give you all the permiossion and i
will hands off take care of everything". The Docker VM goes from 10,204 MB to 14,300 MB. Eight runs at once replaces six
(12-30 12:05): six from the arm queue and two capability lanes (my split). The memory gates on every start stay, so fewer
than eight run while memory is short. Measure run 2 stays on 5c8656ca; the restart changes no harness code.
