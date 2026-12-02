# Quality, operations and measurement for launch (review, 2026-12-02)

Part of the four-part deep review. Scope: whether the quality evidence can be trusted, what a customer receives,
whether runs can be left unattended, how a release is cut, and the ten smallest changes that most raise launch
quality. Read-only: nothing in `src/`, `tests/`, the runs, the models or git was changed. Two kinds of read were made
inside the worker container (`ls`/`cat` of one delivered workspace, and the names of non-secret settings); no value
of a secret was read or printed. Times are JST.

## Executive summary

**Verdict: the harness is close to launch-ready for one narrow thing, and the evidence for that thing is weaker than
the headline "26 of 28" suggests. About 7 to 10 days to a defensible launch if the ten changes below are made and one
release-candidate batch passes first time.**

1. **The batch is honest but small.** 26 of 28 runs passed every hidden test: a 95% interval of 77% to 98%. Verdicts
   right 24 of 28: 69% to 94%. Two runs per family cannot tell a family that works 70% of the time from one that works
   always (a 70% family passes both runs half the time).
2. **Fourteen families are six briefs.** Ten families share one 9-test hidden suite and one 8-test edge set. The whole
   measurement rests on 53 hidden tests and 41 edge tests, used for 669 scored runs since 10-18, and fixes have been
   derived from named losses on them. The one family kept apart for this reason, `shortlinks-api` (held out since
   11-17), has **no scored run at all**.
3. **The verdict is the weakest instrument.** Over the last 14 days (212 scored runs): of 149 "delivered", 20 (13%)
   had lost a hidden test or an edge; of 30 "not deliverable", 15 (50%) had lost nothing. `silent_loss` in
   `scripts/bench/score.py` counts hidden tests only, so the batch's silent edge losses are in no metric; the
   "verdict right?" column was judged by hand.
4. **The benchmark briefs are not what customers write.** Each states its interface line by line with status codes.
   The owner's medium brief (158 words: a page, sign-in, PostgreSQL, Docker, "team collaboration features function
   properly") has failed five times in five attempts, 8 to 40 hours each. Launch must say so at intake instead of
   spending a day and returning nothing.
5. **The delivered product is good and not yet checked as a stranger would use it.** The inspected product has a
   README, start script, Dockerfile, CI file with a dependency audit, unit tests, the locked suite and a licence list,
   and scores 1.0 on handoff. Its README's own start line fails as written (`DATA_DIR` unset raises at startup). In
   the batch a Java product was delivered with 20 failing unit tests in the CI file it ships.
6. **Unattended runs on a frozen version are reliable; the host is not.** The 26 ledgered batch runs had 0 resumes, 0
   model errors and 0 orphan gaps. In the same week the host had four incidents (model servers down, Docker disk
   full, host out of memory, a model outage on swap). Monitoring lives in a chat session's cron. No notification
   destination is configured, which is why a run waited 9.5 hours at a gate.
7. **What is measured is never what is deployed.** The batch froze `18602eb`; about 50 fixes later `742c21e` is live
   with seven scored runs, one of which failed at 34 minutes on a fault the bundle exposed. There are no tags, no
   release branch and no canary set. About 400 fixes landed in the last week.

**Where I disagree with the current plan:** (a) treating the batch as release-candidate evidence; (b) re-running only
the families that failed; (c) spending 12 of 28 runs on stacks the launch definition calls experimental; (d) mutation
score as a headline; (e) continuing the 82-switch measuring programme before launch; (f) more medium-brief effort
before launch; (g) "keep the ports busy", which starves the nightly checks and the release batch.

**The ten changes, in order** (section 6): 1 an automatic verdict-honesty metric; 2 run the held-out family, sealed;
3 a stranger replay of the README and CI as a release gate; 4 notifications required and a deadline on every gate;
5 a partial delivery instead of "failed"; 6 an intake fit check; 7 a run queue; 8 release-candidate mechanics and a
canary set; 9 products in the backup and the production settings rehearsed; 10 a host watchdog outside the chat
session. Seven are under a day each.

**Owner actions that gate launch:** rotate the operator login and take it out of the tracked handbook; set a
notification destination; set `SETTINGS_ENCRYPTION_KEY` and run with `ENV=production`; decide the hosted key (waiting
since 11-18); give the model host memory headroom or a machine of its own.

---

## 1. Is the quality evidence trustworthy?

### 1.1 What the measurement is

| Instrument | Where | What it sees | What it cannot see |
|---|---|---|---|
| Hidden tests | `benchmarks/<family>/hidden/`, 8 to 10 a brief | the brief's listed behaviour through its stated interface | anything the brief does not state; code quality; a brief with no interface section |
| Edge set | `benchmarks/<family>/quality/`, 6 to 8 a brief | malformed input, writes at once, missing ids, long bodies | edges nobody wrote down; page state beyond a few cases |
| Verdict | `src/app/completion_verdict.py` | the release's own gap list, split by regular expression into block / note / cut / known defect | whether a gap is true; a loss no gap names |
| Handoff score | `score.handoff` | files and words exist (README, "test", `PORT`, a CI file) | whether the README's commands work |
| Mutation score | `scripts/bench/mutate.py` | how many small source changes the locked suite notices | whether a surviving change matters to a user |
| Product quality score | `app/analysis/product_quality.py` | static interface, data and service checks | behaviour; gates nothing |

The design is sound in principle: tests written by a person from the brief, never shown to a run, a reference that
must score 100%, false acceptance as the headline rather than the mean. The weaknesses are in sample size, in how
independent the families are, in how long the same tests have been in use, and in the verdict.

### 1.2 Sampling error

Batch of 11-30 (`reports/audits/2026-11-30-measure-batch.md`), Wilson 95% intervals:

| Measure | Observed | 95% interval |
|---|---|---|
| Every hidden test passed | 26 of 28 (93%) | 77% to 98% |
| Every hidden test and edge | 25 of 28 (89%) | 73% to 96% |
| Verdict right | 24 of 28 (86%) | 69% to 94% |

Per family, two runs say almost nothing:

| True pass rate of a family | Passes 2 of 2 | Passes 3 of 3 | Passes 5 of 5 |
|---|---|---|---|
| 90% | 81% | 73% | 59% |
| 70% | 49% | 34% | 17% |
| 50% | 25% | 13% | 3% |

The batch shows this itself: `notes-api` went 4/9 then 9/9, `notes-api-java` 9/9 then 0/9, and run time inside one
family varied up to 3.3 times (`web-todo-react` 213 and 64 minutes; `notes-api-ruby` 55 and 159; `wordstats-cli` 83
and 29). A re-run that passes after a fix (the three "R" runs) is one more draw, not proof the fix worked.

To claim "fewer than 1 in 10 delivered products has a silent loss" at 95% needs about 30 clean runs in a row; "fewer
than 1 in 20" needs about 60. That, not two per family, is the size of a release batch.

### 1.3 The families are not independent, and no longer hidden from the loop

- **Six briefs, not fourteen.** `notes-api` in ten languages shares one hidden file and one edge file. 20 of the 28
  batch runs were scored by the same 17 tests. Distinct tests in the whole measurement: 53 hidden, 41 edge.
- **669 scored runs on the same tests since 10-18.** `score.py` prints each failing hidden test's name and message
  to the agent that then writes the fix. Fixes are general by rule and each has a test, but their *subjects* come from
  these tests: LF.1273 (the hidden deleted-twice test lost in five families, then a kept-when-empty probe), LF.1906-1907
  (the malformed-JSON edge, then the edge probe finds it), the planned page probe for "an edit to an empty value"
  (a quality test lost by `web-todo-react`). The harness now carries a probe for most edges the benchmark holds. That
  is real product value, and it also means a full edge score no longer predicts how an unseen edge fares.
- **The held-out check has never been run.** `shortlinks-api` (held out since 11-17) and
  `notes-api-stale-knowledge` (held out since 11-25) have no file in `data/bench`. `tasks-api-change`, the only
  brownfield family, has two runs, both on 11-04, one of them 0 of 15.
- **The support matrix is hand-kept and stale.** `docs/PRODUCT.md` section 17 says Go, C#, PHP and Ruby have 2 to 4
  scored runs each; `data/bench` holds 12 to 21 each in the last 14 days alone.

### 1.4 The verdict

All 212 own-brief scored runs of the last 14 days (`data/bench`, mixed harness versions, so a trend, not a rate for
one version):

| Verdict | Runs | Nothing lost | Edge lost only | Hidden test lost |
|---|---|---|---|---|
| delivered | 149 | 129 | 14 | 6 |
| delivered with cuts | 13 | 9 | 4 | 0 |
| delivered with known defects | 6 | 6 | 0 | 0 |
| not deliverable | 30 | 15 | 12 | 3 |
| failed | 14 | 0 | 0 | 14 |

- A "delivered" product had lost something 13% of the time. That is the number a customer lives with.
- "Not deliverable" was a false alarm half the time, and "known defects" all six times. A customer told "not
  deliverable" about a working product loses as much trust as one told "delivered" about a broken one.
- The file's own calibration note (`completion_verdict.py` lines 94-109, 427 runs) says the same: "not deliverable"
  lost no more often than "delivered" (39 of 181 against 53 of 246). The answer then was to turn blocking kinds into
  notes. That removes false alarms; it cannot add foresight. Foresight comes only from probes that find losses.
- `result["silent_loss"]` is set only when a hidden test fails (`score.py` line 444). An edge lost under "delivered"
  (textkit-lib round 1, Java re-run) is counted nowhere; the KPI ledger has no column for it.
- The verdict is a list of about 60 regular expressions over gap sentences. Any gap whose wording changes silently
  becomes "blocking". The deep review of 11-29 counted a mean of 11.6 gaps a run, 39% of them false contradiction
  findings. A customer reads this list.

### 1.5 Mutation score: I disagree that it is a headline problem

Batch: median 0.67 for the locked suite, 0.83 with unit tests; 8 of 25 below 0.5; 6 of 25 resting on fewer than six
conclusive changes. But `reports/audits/2026-11-29-mutation-survivors.md` read 178 survivors: 21% a user would
notice, 13% held by no test at all, and 19 of those 23 in browser products. A score of 0.25 from 12 changes has an
interval of roughly 0.09 to 0.53 and is mostly equivalent or environment-only changes. Keep the probe as a
diagnostic and as a source of new edge tests; stop quoting it as suite strength for services. The measure that
matters is the edge-loss rate under "delivered", plus page-state coverage for browser products, where the real gap is.

### 1.6 Are the families representative of real briefs?

No, and this is the largest gap between the evidence and a launch.

| | Benchmark brief | The owner's medium brief (`tests/brief_medium.md`) |
|---|---|---|
| Length | 210 to 400 words | 158 words |
| Interface | every route, status code, label, `start.sh`, `PORT`, `DATA_DIR` stated | none |
| Parts | one service, or one page, or a page and its service | page, service, PostgreSQL, migrations, Docker, API docs |
| Criteria | checkable lines | "Team collaboration features function properly" |
| Outside services | none | a database server |
| Result | 26 of 28 | 0 of 5 delivered (11-22, 11-24, 11-25 twice, 11-29 to 12-01) |

A real customer brief is vague, names a page and accounts, and usually a database. The benchmark measures whether
the harness can *build to a contract*. It does not measure whether intake can *produce* the contract from a vague
brief, which is the first thing a customer exercises. `INTAKE_ASKS_FIRST` is listed "never fired"
(`docs/improvement-plan.md` section 2).

### 1.7 What a launch needs in addition

| Measure | Why | Cost |
|---|---|---|
| Verdict-honesty table, automatic, per batch | section 1.4; today it is hand-judged by the agent that builds | under a day |
| A sealed held-out set: `shortlinks-api` now, two more briefs later; the scorer prints counts only, never test names | the only check on tuning to the tests | hours, then a day per new brief |
| Vague-brief variants of three families: the same product described in five sentences, with an answer sheet the bench gives when intake asks; hidden tests unchanged | measures intake, which customers hit first | 2 to 3 days |
| A stranger replay: README and CI commands run word for word in a clean container | section 2 | 1 to 2 days |
| A person's spot review of 1 delivered product in 5 before launch (20 minutes each, a fixed checklist) | no automated measure reads code or wording | 2 hours a batch |
| Canary set after every deploy: `textkit-lib`, `notes-api`, `web-todo-react`, `tasks-api` (about 5 hours on two slots) | a bundle that regresses is found before it is measured or shipped | none to build |
| Release batch sized by the claim (section 5) | section 1.2 | about 41 hours |

---

## 2. The delivered product

Inspected read-only: batch run `M notes-api 2` (run-6cc1813c, 9/9, 8/8, "delivered", handoff 1.0, 62 minutes).

### 2.1 What the customer receives

| Item | Present | Note |
|---|---|---|
| Product code | 4 files, 287 lines | readable, documented |
| Unit tests | 338 lines | |
| Locked acceptance suite | 3 files, 729 lines, with its own `conftest.py` that starts the service | a real asset for the customer |
| `README.md` | install, start, test, configuration table, route table | see 2.2 |
| `start.sh` | reads `PORT` and `HOST` | |
| `Dockerfile`, `.dockerignore` | non-root user, data volume, run line in a comment | |
| `.github/workflows/notes-api.yml` | install, unit tests, acceptance tests, `pip-audit` | |
| `docs/third-party-licences.md` | 25 packages | read from the build environment, see 2.2 |
| `docs/` process documents | specification, plan, reviews, decision log, sprint summary, release evidence | |
| `DELIVERY-NOTES.json` | 7 notes | machine file, written after the last commit (untracked) |
| git history | 11 commits with clear messages | |
| Product archive and `HANDOVER.md` | built on download (`app/sprint/product_archive.py`) | leaves out caches and harness files |

This is more than most generators hand over. The handoff score reaches 1.0 on 39 of the 43 runs scored this week.

### 2.2 What is wrong or missing for a paying user

Found in this one product:

- **The README's start line fails as written.** The README says `sh start.sh`. `notes_api/main.py` lines 27-29 raise
  `RuntimeError("DATA_DIR environment variable is not set")` at startup when `DATA_DIR` is unset, and `start.sh` sets
  no default. (Read from the code, not executed.) The acceptance suite, the hidden tests and the Dockerfile all set
  `DATA_DIR`, so every check passes. The handoff check only looks for the words.
- **The configuration table is cut mid-sentence** ("The service requires this variable and will").
- **The test section misleads**: it says the acceptance tests need the service running in another terminal; the
  suite starts its own.
- **The route table lists `POST /notes` twice** and gives no request or response body. The service is FastAPI, which
  serves its own API documentation; the README does not say so.
- **No pinned versions or lock file**: `fastapi>=0.165,<1`. The product that passed is not the product a customer
  installs next month; the shipped CI can turn red with no change.
- **The licence list is of the build environment, not the product**: it names `aiosqlite`, `opentelemetry-api`,
  `Pygments` and `pip`, none of which `requirements.txt` asks for.
- **No licence or ownership statement for the generated code itself.**
- **Delivery notes are in harness language**: "`False` made `True`, and every test that passed still passed (one of
  3 conclusive change(s) of 4 tried)". Four of the seven notes are intake assumptions answered "as the brief states
  it, nothing added", which tell the reader nothing.

Found across the batch:

- **Products ship with a CI file that fails on day one.** `notes-api-java 1` was "delivered with known defects" with
  20 unit tests failing; `notes-api-csharp` shipped 3 and 2 failing; `notes-api-js 1` had 12 set aside. The CI file
  runs the unit tests. The verdict treats a failing unit test as a note (calibrated: it does not predict a hidden
  loss), which is right for the verdict and wrong for the handoff: the customer's first push is red.
- **No deploy guide** beyond the Dockerfile comment: no compose file, health check, data backup or upgrade note.
- **No security results in the pack.** The harness runs a secret scan and an advisory check at release and puts
  `pip-audit` in CI, but the customer receives no dated result ("0 known advisories in 25 packages on 12-01").
- **No `.env.example`, no version, no changelog.**

### 2.3 What to do

One gate fixes the first group and the CI problem: replay the README's install, start and test lines and the CI
file's commands, word for word, in a clean container with only the environment the README states (change 3). The
README is then written *from* the commands that passed, and a unit test that is set aside is also left out of CI
with a file that names it. Pinned versions, a product-only licence list, a one-page security result and delivery
notes in the customer's language are each under a day and come after the top ten.

---

## 3. Operations

### 3.1 Unattended reliability

| Evidence | Reading |
|---|---|
| Batch, 26 ledgered runs: 0 resumes, 0 model errors, 0 orphan gaps, 1 segment each | on a frozen version with no deploys, runs are reliable unattended |
| 12 deploys between 11-30 and 12-02; "deploys into the run restarted stages in flight (about a dozen tonight)" (medium rerun review) | deploys are the main cause of disturbance, and they are self-inflicted |
| 11-26 02:07 `model_unavailable` while the host swapped; 11-26 23:37 model servers down; 11-29 19:06 Docker's disk 99% full (147 GB of build cache); 11-30 09:51 host out of memory, Docker killed | four host incidents in seven days: roughly one every two days |
| Each has a fix or a check now (LF.1438 outage wait, LF.1800-1803 disk checks, `free -g` rule) | the checks are warnings read by the agent; nothing acts when no session is open |

The host is a 91 GB workstation that also runs two model servers (about 46 GB), a desktop, an editor and two other
projects' containers (seen running today). Available memory now is 35 GB. This is the launch's largest reliability
risk and it is outside the harness.

Orphan recovery, the 120-second restart lock, `ship-live`'s pause-at-boundary and the deploy lock are careful work
(`scripts/loop/ship_live.sh`). The rules around them (never restart within two minutes, never grow the pool, do not
start a deploy during the backup window, start a run in a call of its own) are operator knowledge in
`docs/HANDOVER.md` section 6, not guards in code. A person other than the current agent would trip on them.

### 3.2 Run time and cost (the batch, 28 runs)

| | p50 | p75 | p90 | max |
|---|---|---|---|---|
| Wall minutes | 73 | 118 | 166 | 217 |
| Active minutes (26 ledgered) | 68 | 106 | 170 | 217 |
| Input tokens | 3.9 M | | 13.5 M | 24.3 M |
| Output tokens | 0.38 M | | 0.80 M | 0.94 M |
| Model calls | 150 | | 404 | 627 |

By family (minutes, run 1 and run 2): textkit-lib 30, 13; wordstats-cli 83, 29; notes-api 59, 62; -js 65, 51; -go
71, 53; -hono 75, 64; -csharp 50, 106; -rust 84, 127; -php 85, 127; -ruby 55, 159; -java 157, 115;
fullstack-bookmarks 105, 55; web-todo-react 213, 64; tasks-api 181, 217.

- 67% of output tokens are reasoning (median); the model is busy 82% of a run's wall time.
- 206 defects raised, 63 fixed, 125 left open, across runs that almost all passed: the internal defect signal is
  mostly noise (the handbook says 63% of defects are about tests), and it is where the time spread comes from.
- What to tell a user at the start: "usually 1 to 2 hours, up to 4"; a service with accounts, 3 to 4.

### 3.3 Throughput and the cheapest way to more

- The batch finished 28 runs in 29.7 hours on two slots: **0.94 runs an hour, about 22 small runs a day.** The two
  slots were occupied 72% of the time; the rest was the gap between a run ending and the loop starting the next.
- The deep review of 11-29 measured two runs using about 1.8 of 4 model slots, and the server giving 276 tokens a
  second at two requests and 406 at four. About a third of the paid-for capacity is idle.
- A third run today is refused outright (`RunQueueFull`, `src/app/server/runner.py` line 1552). Ten invited users
  will meet that message on day one.

Cheapest steps, in order:

| Step | Gain | Cost |
|---|---|---|
| A queue with a position and an estimate (change 7) | no refusals; the two slots stay full without a person | a day |
| Try three runs at once on the current servers, measured on one canary set | up to about 1.4 times, if the 4-slot throughput holds | a day of runs; the owner's server settings are unchanged |
| A hosted model for overflow and for judgement stages | removes the ceiling; by the repo's own price table (`cost_tracker.py`, not verified by me) a median batch run's tokens are about 0.6 USD on the Haiku tier and 11 USD on a Sonnet tier, before caching, and a stronger model would make fewer calls | the owner's key, approved on 11-18 and still waiting; this one action also settles the Rust question |
| A second local machine | doubles capacity and removes the single host | hardware; weeks |

For a beta of 5 to 10 users with small briefs, 22 runs a day is enough if a queue exists. It is not enough if medium
briefs are accepted: one occupies a slot for 10 to 40 hours.

### 3.4 Failure experience

What happened to the owner's medium run (run-9e390449): started 11-29; waited at an escalation from about 00:26 to
10:02 on 12-01 because nobody was told; a stage looped 160 steps; it ended "failed" at 15:28 with 4 of 17 criteria
proven. Medium 3 ended "failed" with two sprints accepted and 9 of 13 criteria passing. In both cases the customer
receives nothing.

The mechanisms mostly exist and are not connected:

- `stall_notices.py` sends a webhook or email for a stalled run, a waiting gate and a failed run. In the live
  worker `NOTIFY_WEBHOOK_URL` and `NOTIFY_EMAIL` are empty. `loop.sh ready` does not mention it.
- A thorough-delivery design or suite gate waits for ever by design (`approval_timeouts._held_for_a_person`). A
  waiting run still holds one of the two slots.
- A run past twice its sprint budget fails; the last accepted sprint's commit and `best_attempt` exist but are not
  offered as a result.

What the product should do instead:

1. **Before the run:** say whether the brief is inside what has been measured, and the expected time (change 6).
2. **At a gate:** tell the person at once, and again at intervals; show what happens at the deadline ("in 4 hours
   this run is parked and its slot released; you can answer later and it resumes").
3. **At a stop:** deliver what was proven. "Partial delivery: 9 of 13 criteria proven, sprints 1 and 2; sprint 3 not
   built; here is why", with the archive of the last accepted sprint (change 5). Never a bare "failed" when a sprint
   was accepted.
4. **In the words of the brief:** the reason for a stop is the criterion and what was measured, not a stage name.

### 3.5 Security, isolation and secrets

| Item | State | For launch |
|---|---|---|
| Command sandbox | live in container mode through the socket proxy (`DOCKER_HOST=tcp://docker-proxy:2375`, no raw socket in the worker); dropped capabilities, read-only root, no network except installs | good |
| `.env` and the handbook disagree | `.env` says `SANDBOX_EXECUTION_MODE=in-container`; the running worker says `container`. The safe mode depends on the overlay being named at every `docker compose` call; the handbook notes `deploy` does not read it | make `ready` fail when the running mode is not `container` |
| `ENV` | `development` in the live worker; development relaxes the secret rules; the production overlay (Caddy, TLS, closed port) is not what runs | rehearse the production overlay once before any outside user |
| `SETTINGS_ENCRYPTION_KEY` | empty in the live worker; stored provider keys fall back to a derived key | owner sets it; keep a copy outside the host |
| Operator login | in tracked `docs/HANDOVER.md` in clear, pushed to the remote; older credentials remain in git history | owner action, already decided (11-18 decision 6); it is a launch blocker, not a note |
| Egress | no network-level filter; the `net-floor` sidecar is approved and unbuilt; installs get a bridge network | acceptable for invited users and the owner's briefs; state it |
| Docker API | the endpoint-filtering proxy is live; the stricter body-validating broker is built and commented out | wire it after launch, at a run boundary |
| Tenancy | fields and scoping exist; isolation between users is "not a tested product claim" (`docs/PRODUCT.md` 17) | before inviting anyone: one test that user A cannot list, read, steer or download user B's run (cross-cutting; I did not verify the routes) |
| Product secret scan, dependency age gate, advisory check | built in | include the results in the delivery pack |

### 3.6 Backups, upgrades, observability

- **Database backup is good**: nightly `pg_dump`, a restore check that counts runs (964 of 966 on 12-02), a copy to
  another disk, 7 daily and 4 weekly kept.
- **Products are not backed up.** Workspaces, archives and transcripts live in the `appdata` volume (210 GB used)
  on Docker's own disk; the nightly removes finished runs' workspaces after 60 days. A lost volume loses every
  delivered product. `.env` (the secrets) is in no backup either.
- **The nightly's pack verification has been skipped two nights running** ("2 runs are live"); with the rule that a
  free slot gets a run at once it will be skipped every night. 100 of 233 pack pins are a major version behind.
- **Upgrade path**: `loop.sh deploy` rebuilds and restarts; `loop.sh rollback <sha>` retags one of the last five
  images. No tags, no changelog, no stated rule for a database change across a rollback (unverified: I found no
  migration tool; schema creation is under an advisory lock). Rehearse one rollback before launch.
- **Observability**: the run doctor, audit, effects and KPI ledger are strong for diagnosis after the fact. For
  operation there is no alerting: Prometheus metrics are exposed and nothing scrapes them, and the 15-minute audit is
  a cron inside a chat session that "dies with the session" and expires after 7 days.
- **On-call for a beta**: one host-level timer that checks the model endpoint, memory, both disks, the worker, stalled
  runs and waiting gates and posts to the same webhook (change 10). One person reachable in working hours is enough
  if failures are partial deliveries and parked runs rather than silent losses.

---

## 4. Release engineering

### 4.1 Today

- One branch (`harness-hardening-session`), deployed from its head. 313 commits since 11-26; fix numbers LF.1503 to
  LF.1912 in about a week. Both suites (24,015 tests) are green before a push.
- A Measure batch freezes one SHA for about 30 hours. Fixes found are built and held, then deployed as a bundle.
  The batch result therefore describes a version that stopped being deployed the day the batch ended.
- After the batch: `c44e388` (3 re-runs), then `742c21e` (4 learning runs; the first failed at 34 minutes on a false
  "never ran" message, fixed as LF.1912). `docs/STATE.md` says the committed and deployed commits differ.
- "Release candidate" is defined only as "three clean runs per family" (owner 11-10) and has been paused since 11-18.

The frozen batch was the right decision and gave the first trustworthy numbers. The missing half is that nothing
keeps the measured version as the released one.

### 4.2 A release candidate, concretely

1. **Cut.** Tag a commit `rc-N` on a `release` branch. The working branch carries on. Only a fix for a fault that
   changes a result is cherry-picked onto `release`; each such pick restarts the count for the families it can
   reach (all of them unless the fix is in one stack pack).
2. **Before any run** (about 6 hours): both suites; pack verification for the supported packs; the canary set of
   four; one rollback rehearsal to the previous tag.
3. **The batch** (about 41 hours on two slots): the ten supported families (`notes-api`, `-js`, `-hono`,
   `wordstats-cli`, `textkit-lib`, `web-todo`, `web-todo-react`, `fullstack-bookmarks`, `-py`, `tasks-api`) three
   runs each, and the sealed held-out set three runs each: 39 runs. Experimental stacks get one run each afterwards,
   for information; they do not gate.
4. **Pass rule**, all computed by the scorer, none by hand:
   - no silent loss: no run with a verdict of delivered (with or without cuts or known defects) that lost a hidden
     test or an edge; zero in 39 bounds the true rate below about 8%;
   - at least 35 of 39 delivered with nothing lost;
   - no run failed on a harness exception; no false "not deliverable" on more than 2;
   - the stranger replay passes on every delivered product;
   - p90 wall time within 180 minutes for the supported set.
5. **A person's review** of eight delivered products against a one-page checklist (about 3 hours).
6. **Release**: the tag is what is deployed for users. A deploy to the user-facing install happens only from a tag
   that passed, at a moment with no run live.

### 4.3 Cadence and rollback

- Two tracks on one machine cannot both have the slots. Until launch: the working branch gets the slots only while
  no candidate batch is running; the rule "a free slot gets a run at once" is suspended for the batch and for the
  nightly window.
- Fix bundles for the working branch: deployed at most once a day, followed by the canary set before any run on it
  counts.
- Stop adding switches until launch. 82 switches at two runs an arm per family is thousands of runs at 22 a day; 51
  of 58 had no firing signal at the last count. The set that is on in the candidate is the product.
- Rollback is the retag that exists; add the rehearsal, and a line in the tag's notes saying whether the database
  changed.

---

## 5. Where the existing plan and the evidence disagree

| Plan or practice | Evidence | Recommendation |
|---|---|---|
| "If all deliver correctly, small briefs are a release candidate" (batch decision) | n = 2 a family; six briefs; intervals in 1.2 | a candidate batch of the size in 4.2 |
| Re-run only the families that failed or got a wrong verdict | one more draw each; passes prove little | the whole supported set, three each, on one tag |
| Two runs for each of 14 families | 12 of 28 runs went to stacks the launch definition (11-18 decision 5) calls experimental | three each on the supported ten; experimental ones once, for information |
| "Verdicts 24 right, 3 partly, 1 wrong" | judged by hand; `silent_loss` ignores edges; 13% of "delivered" lost something over 14 days | change 1 |
| Mutation scores 0.25 to 0.42 as weak suites | 12 or fewer changes each; 79% of survivors not user-visible; the real gap is page state | report edge loss; use survivors to write edges |
| Medium briefs "then get their own effort" | five failures, about 95 hours of slot time, the same classes of cause each time (suite spends a shared limit, reading stages loop, time budget) | not before launch; an intake fit check and partial delivery first |
| The switch measuring register as ongoing work | cannot finish at this throughput | freeze for launch |
| Keep both slots busy at all times | starves the nightly verification and the candidate batch | suspend during those windows |
| Hosted test waiting on the owner's key since 11-18 | it gates the capacity answer and the Rust decision | decide this week, either way |
| Held-out families exist | never run | change 2, today |

---

## 6. The plan: ten smallest changes with the largest effect

Sizes: S under a day, M one to two days. Each acceptance test is one that fails on today's code.

| # | Change | Size | Acceptance test |
|---|---|---|---|
| 1 | **Verdict honesty, automatic.** `score.py` sets `silent_edge_loss` (a delivered verdict with an edge lost) and `false_alarm` (not deliverable with nothing lost); both go to the ledger; `bench-report` prints the table of 1.4 for any commit or tag. | S | Scoring a stored result with verdict "delivered", 8/8 hidden and 6/7 edges gives `silent_edge_loss` true (today no field is set). The report over the 28 batch runs prints 1 silent edge loss and the false alarms without a hand column. |
| 2 | **Run the held-out set, sealed.** `shortlinks-api` three times now. For a family with `held_out_since`, the scorer's printed output and the product review give counts only; names and messages stay in a file the fixing session does not read. | S, plus about 4 run-hours | Three scored `shortlinks-api` files exist in `data/bench`. A test feeds the scorer a failing held-out result and finds no test name in its printed lines. |
| 3 | **Stranger replay as a release gate.** At release, in a clean container with only the environment the README states: its install lines, its start line (must answer health), its test lines, then the CI file's commands. The README's start and test sections are written from the commands that passed. A unit test set aside or shipped failing is left out of the CI file and named in a file beside it. Handoff gains `readme_start_works` and `ci_as_shipped_passes`. | M | A fixture product whose start needs a variable the README does not give fails the gate (the inspected product would). A fixture with one failing unit test ships a CI file that passes and a file naming the test. |
| 4 | **Nobody waits unseen.** `ready` warns, and the start form says, when no notification destination is set. Every gate has a deadline, thorough gates included: at the deadline the run is parked as "needs your decision", leaves the in-flight count and resumes on an answer. The notice says what will happen and when. | S | With no destination set, `ready` prints the warning. A run waiting past its deadline is not counted by `count_in_flight`, and an approval then resumes it. |
| 5 | **Partial delivery instead of "failed".** A run that stops (budget, escalation limit, a stage with no answer) after at least one accepted sprint ends "delivered in part: n of m criteria proven", with the archive of the last accepted sprint's commit, the unproven criteria named, and the reason in the brief's words. | M | A stored state with two accepted sprints and a failed third ends with that status and an archive whose suite passes; today it ends "failed" with no archive. |
| 6 | **Intake fit check.** Before the first model call past intake: the criteria count, whether the brief needs a database server, a page with a service and accounts, or a stack marked experimental, compared with the envelope the ledger has measured. Outside it: a plain notice ("briefs like this have not yet delivered; expect a partial result in about N hours"), an explicit confirm, and the time estimate from the family's p50 and p90. | S to M | `tests/brief_medium.md` gets the notice and needs a confirm; `benchmarks/notes-api/brief.md` does not. The estimate shown for a small service is within the ledger's p50 to p90. |
| 7 | **A run queue.** A run past `MAX_CONCURRENT_RUNS` is queued in order, shows its position and an estimate, and starts when a slot frees. | S to M | Starting a third run returns "queued, position 1" rather than `RunQueueFull`; it is dispatched when a run ends; cancel removes it. |
| 8 | **Release-candidate mechanics.** `loop.sh rc cut <sha>` tags; `loop.sh rc status` counts, for that tag only, runs per family, silent losses, false alarms, failures and p90 against the pass rule of 4.2; `loop.sh canary` starts the four canaries and reports against the last tag. The support matrix's evidence is generated from the ledger. | S | `rc status` on the batch commit prints 26 of 28, 1 silent edge loss, and "not passed: fewer than 3 runs for every family". The matrix test fails when the hand table and the ledger disagree. |
| 9 | **Products in the backup; production settings rehearsed.** On delivery the product archive is written to the object store folder and copied by the nightly to `BACKUP_DIR`; the restore check opens one. `ready` fails when the running sandbox mode is not `container`, and warns on `ENV=development` or an empty `SETTINGS_ENCRYPTION_KEY`. One rehearsal of the production overlay. | S | After a delivered fixture run an archive exists under the backup copy and the check opens it. With the mode set to `in-container`, `ready` exits non-zero. |
| 10 | **A watchdog outside the chat session.** A host timer every 5 minutes: model endpoint answers, available memory, both disks, worker heartbeat, stalled runs, waiting gates; posts to the notification destination; below a memory floor it pauses runs at their next boundary instead of letting the host kill Docker. The nightly's pack verification runs whatever is live, or the slots are held for it. | S | With a faked reading of 6 GB available, the watchdog asks for a boundary pause and posts once. With the chat session closed, a stalled fixture run still produces a notice. |

**Order and time.** Day 1: changes 1, 2, 4 and the canary part of 8. Days 2-3: 3, 5, 6. Day 4: 7, 9, 10, then cut
`rc-1`. Days 5-6: the candidate batch (about 41 hours). Day 7: the person's review and the owner's actions. If the
batch fails its rule, each further attempt costs about two days.

**Next five, after these:** pinned versions and a lock file in every delivered product; a licence list of the
product's own dependencies and a statement for the generated code; a one-page security result in the pack; delivery
notes in the customer's words with the gap list cut to what a reader can act on; vague-brief benchmark variants with
an answer sheet for intake.

## 7. Notes for the other reviewers

- **Fix loop and context:** 125 of 206 defects left open across passing runs, 67% of output as reasoning, and a
  3.3-times spread inside one family are efficiency findings that decide p90 time and so capacity. The reading-limits
  review (11-30) and the deep review (11-29) have the causes.
- **Product and intake:** the gap between the benchmark briefs and a customer's brief (1.6) is a product question
  before it is a measuring one; the vague-brief variants need the intake design to settle first.
- **Architecture:** the verdict as regular expressions over gap sentences (1.4) wants typed gaps; 400 fixes a week
  with 24,015 tests is a maintenance load a release branch does not remove.
- **Documents:** `docs/STATE.md` still lists 11-24 and 11-25 runs as "the last three" and next actions from 11-25;
  the `:8888` and `:1234` ports it and the plan mention are gone.

## 8. Limits of this review

- The 14-day verdict table mixes harness versions; it is a trend. Per-version rates need change 1 and a tag.
- One delivered product was read in full; the cross-batch product findings come from the batch report and the
  ledger, not from reading each workspace.
- The README start failure was read from the code, not run.
- Hosted prices are the repository's own table; I did not check them against a provider.
- Tenancy isolation and database behaviour across a rollback were not tested; both are marked unverified above.
- Two batch runs (`notes-api-java 2`, `notes-api-rust 2`) have no ledger row, so token and KPI figures are for 26.
