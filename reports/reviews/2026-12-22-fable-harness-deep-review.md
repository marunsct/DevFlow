# Deep review of the whole harness, 2026-12-22

Written for the owner. Read-only: nothing in `src/`, `tests/`, `scripts/`, `docs/`, the runs or the model server was
changed. It builds on today's plateau review (`reports/reviews/2026-12-22-fable-quality-plateau-review.md`) and does
not repeat it: suite strength, brief misreadings, open defects, unit tests not run, 41 versions in 365 runs and the
unmeasured switches are taken as given. This review covers the seven other angles.

Figures were computed today from `git log`, the source tree, `data/kpi/ledger.csv` (last 300 rows), the last 200
`data/kpi/run-*.json` records, `loop.sh audit` and `effects` on two finished runs, the compose files and read-only
checks inside the worker container. Limits are in section 10.

## 1. The answer in short

1. **The sandbox is not a boundary, and the harness's own secrets are readable by any code an agent writes.** This is
   the one finding that must be closed before any outside user is invited.
2. **Small briefs work; medium briefs have never worked.** Seven medium runs, seven failures, under 1% of capacity
   spent on them. A real user's brief is medium.
3. **The operation depends on one AI chat session.** Nothing outside it watches the runs or alerts the owner.
4. **The code only grows.** 60,000 lines on 10-01, 253,000 today; 662 Python files added and 12 deleted in the
   project's life. The harness reads model prose through 2,148 compiled patterns.
5. **Time goes to the wrong stages.** The specification takes 29% of all output tokens, the builders about 3%. The
   second pass (after the first test round) is longer than the first. 70% of runs pass through the "escalation" stage,
   which was designed as the exception.
6. **The test suite is large but protects less than its size suggests.** 19,594 tests in 169 seconds, no test that runs
   the whole graph, and roughly a quarter of it pins prompt wording.
7. **What is good is substantial** and listed per section: the pack layer, the release verdict, the records and
   tooling, authentication, the preview design, nightly backups with a restore check.

## 2. Architecture and control flow

**Keep.** One factory for every role agent. The `stage` field as the single source of "what runs next". Checkpoints in
Postgres with orphan recovery. The honest release verdict (`completion_gaps`). Splitting nodes out of `workflow.py`
into `graph/nodes/` (started, not finished).

**Wrong.**

- **The graph is a hand-written state machine inside one file.** `src/app/graph/workflow.py` is 11,453 lines with 330
  top-level functions. It registers 50 nodes, and 39 of them route through one function (`_route_from_stage`) to a
  target set that is every node. The graph library's structure therefore checks nothing: any node may send the run
  anywhere. The file has been changed in 423 commits since 10-01. *Severity: high.*
- **Complexity is concentrated in a few very long functions.** 18 functions are 300 lines or longer:
  `create_runs_router` 1,633 (`server/runs.py`), `build_settled_answer_middleware` 1,016, `test_and_triage_node` 656,
  `_reviewed_and_locked` 576, `technical_lead_node` 540, `_review_the_milestone` 518, `release` 475,
  `_run_gated_agent` 453. Nine files exceed 3,500 lines (`tools/repository.py` 8,619, `acceptance/suite.py` 7,870,
  `analysis/integration_checks.py` 7,581, `tools/sandbox.py` 6,328). *High.*
- **Growth without deletion.** Python lines in `src/`: 59,900 (10-01), 130,100 (11-01), 228,500 (12-01), 253,200
  (today). Files added by month: 134, 202, 277, 49. Files ever deleted: 12. Each fix adds a module; 137 modules in
  `agents/` alone, many holding one rule. 425 distinct fix numbers are cited in source comments. *High.*
- **The harness understands the model and the tools by pattern.** 2,148 `re.compile` calls in `src/app`
  (`acceptance/suite.py` 191, `analysis/integration_checks.py` 145, `acceptance/interface_contract.py` 91). The audit
  of a clean run today still printed "rules that could not apply: runner_totals 4, contract_ids 1". Every new phrasing
  by the model is a new fix row; this is the engine behind the fix count never falling. *High.*
- **The exception path is the normal path.** 139 of the last 200 runs contain an `escalation` stage. The run audited
  today shows the usual form: "design: 1 architecture review(s), escalated", after which the run builds from the
  latest design anyway. A review whose verdict is overridden in most runs is cost without control. *Medium.*
- **Loops are bounded by many independent caps.** 102 cap constants and 157 distinct environment variable names are
  read in `src/app`. Test rounds: median 5, 72 of 300 runs at 8 or more, maximum 29. Acceptance authoring: median 4
  author visits and 3 review visits before the lock. *Medium.*
- **Mechanisms that leave no trace.** Of 142 switch names recorded "on" in the last 300 runs, 89 were on in at least
  100 runs and have no "fired" record in any of them; 10 more fired in under 5% of runs. Some certainly act (reply
  salvage, tests-only writes) and simply do not report; others never act. The data cannot tell the two apart, and
  `loop.sh effects` on a normal run prints "not reached" for about half its lines. *Medium.*

## 3. Agents and prompts

**Keep.** Dynamic instruction injection, the per-run frozen reading of prompt switches (it protects the server's
cache), the measured prompt-block shares in the ledger, structured responses for documents.

**Wrong.**

- **The rule text is large and scattered.** I counted 244 distinct prompt-text constants of 200 characters or more,
  299,000 characters in total, across `agents/` (122), `acceptance/` (40), `graph/` (36), `tools/` (20) and others.
  This is a lower bound: text built inside functions is not counted. 679 test files carry the banned-words check, so
  there are several hundred separately tested prompt rules. No single place shows what one stage is actually told.
  *High.*
- **The static role prompt is not the problem; the assembled request is.** System prompts are 2,000-13,000 characters
  and 6% of input tokens. The rest of an average prompt: project memory 25%, the stage request 22%, the specification
  21%, conversation 15%, tool descriptions 6.5%. In one run today the technical lead's opening request was built at a
  median 285,000 characters and cut to 187,000, for a notes API. *High.*
- **The specification is oversized for the product, and everything downstream pays for it.** The architect produces a
  median 146,000 output tokens a run (maximum 640,000) over 21 calls, for briefs of about ten criteria. That is 29% of
  all output tokens. The document then occupies a fifth of every later prompt, and is the source of the invented
  rules the plateau review traced losses to. *High.*
- **Rules accumulate one case at a time and are never retired.** The architect's module has 34 commits since 10-01,
  the specialists' 72, the suite author's 241. No rule has a recorded test of whether the model follows it; the tests
  prove the sentence exists. Whether rules contradict one another I did not verify. *Medium.*

## 4. Model use and efficiency

A median run (last 300): 95 wall minutes, 160 model calls, 6.2 million input tokens, 0.5 million output tokens, 60% of
input served from cache, 55% of output is reasoning, 47,000 tokens per accepted criterion.

**Keep.** The ledger itself (136 columns) is an unusually good instrument. Cache discipline works: 76% cached in the
run audited. Redundant reads (2.4%) and identical calls (1.7%) are low; that waste has been dealt with.

**Wrong.** Share of output tokens by stage, last 200 runs:

| Stage | Calls a run | Output share | Input share |
|---|---|---|---|
| Specification (architect) | 23 | 29% | 6% |
| Defect fixing | 24 | 15% | 10% |
| Technical lead | 16 | 15% | 11% |
| Suite authoring | 34 | 15% | 17% |
| Suite review | 21 | 2% | 15% |
| Drafting | 13 | 4% | 3% |
| All specialist builders | 30 | 3% | 25% |

- **The product itself is the smallest part of the work.** Specification, suite authoring and fixing produce 59% of
  the output; the builders 3%. The suite's authoring and review take 55 calls and 32% of input before a line of
  product exists. *High.*
- **The second pass costs more than the first.** Mean 58 minutes against 40. In the run audited, 21 of 27 fix minutes
  had no recorded source and 22.5 had no recorded outcome. Across 300 runs, fix time with no outcome averages 10.6
  minutes a run against 2.5 minutes that ended in a fix. *High.*
- **More than half the model's time is reasoning** (55 of 96 active minutes). The suite reviewer read 71 times across
  15 files in one run (4.7 reads a file). *Medium.*
- **Idle time from the operation, not the model.** 115 of 300 runs were resumed at least once; orphan gaps total 169
  hours, a mean of 34 minutes a run. *Medium.*

## 5. Reliability and operations

**Keep.** Builds from a clean worktree of a named commit, deploy locks, five image tags for rollback. `ship_live.sh`
pauses at a stage boundary. Orphan recovery resumes by itself in about two minutes. The 03:00 host cron: pruning,
disk check, `pg_dump`, a nightly restore check (1,511 of 1,515 runs restored on 12-22), a copy to a second disk.
Compose services have health checks and memory limits. `docs/STATE.md` as the one entry point.

**Wrong.**

- **No monitoring outside the chat session.** The 10-minute audit, the watchers and the waits are session crons that
  end with the session. The only host cron is the nightly one. Nothing notifies the owner. *Critical for a service
  with users.*
- **Recovery is by hand for everything except a worker restart**: model-server crash, a full disk in the daytime, a
  Docker hang, low memory, power-off. The host is shared with about ten unrelated containers and the model servers;
  `/home` is 81% full. *High.*
- **Backups leave out the evidence and are not encrypted.** The dump (6.4 GB) holds the database, with password hashes
  and briefs, in a file readable by the group. Products (17.7 GB) and transcripts (13.6 GB) live only in one Docker
  volume. *High.*
- **The suite.** 2,150 files, 247,000 lines (as large as `src/`), 12,574 test functions, 19,594 cases, 169 seconds.
  - No test runs the graph from intake to release with a scripted model. Interactions between fixes are found only by
    live runs lasting hours. *High.*
  - About 20-30% pins prompt wording (679 files with the banned-words check; about 1,100 "is told / says" test names).
    *High, as false confidence.*
  - Against the project's own testing skill: 20 files read source with `getsource`; 473 files call private functions;
    2,810 `monkeypatch.setattr` lines; 23 test files contain run ids, against `AGENTS.md`. *Medium.*
  - The loop runs the suite with coverage off, so the 80% floor in `pyproject.toml` is never applied; the CI workflow
    triggers only on the branch `main`, and the loop pushes `harness-hardening-session` (not verified on the remote).
    *Medium.*
- **One long session is the operator.** 112 memory files, about 29,000 words, at least 8 marked superseded. *Medium.*
- **Leftovers** at the repository root and in `data/` (`checkpoints.sqlite`, `runs.sqlite`, `patch2.py`,
  `patch_workspace.py`, a 12 MB transcript, three empty database files). All ignored by git. *Low.*

## 6. The product a real user would meet

**Keep.** The brief is measured before the run starts, with a forecast and a confirmation for a brief that is too
large. A "Needs you" inbox and browser notifications. Failure advice in plain words, with Resume, Rewind, Clone and a
Run doctor. Download, hand-over pack, preview, delivery to a Git repository. The README is honest about the small
envelope.

**Wrong.**

- **Medium briefs: seven runs, seven failures** (11-22 to 12-18; 8 to 39 hours each on the local model; $67.40 on the
  hosted one before it stopped in sprint 1). The medium brief has no hidden tests, so none was scored. Recorded causes
  recur: scope the brief never asked for is locked into tests (a rate limit, twice); the fix loop does not converge
  at size (42 defects raised, 1 closed in one run); sprints are accepted with criteria deferred and nothing is ever
  built on a green base; caps and budgets do not scale; 47% of one run was waiting at gates. A copy experiment
  (`reports/audits/2026-12-09-medium-copy-experiment.md`) took a failed product from 36 to 56 of 73 tests with three
  or four one-line repairs: the product was close, the harness could not finish it. *Critical for real use.*
- **The new-run form has about 25 inputs**, and the paid hosted-model box defaults to on (`Home.tsx:96`). A one-click,
  unconfirmed model-pin control ended the $95 hosted run. *High.*
- **An interrupted run offers only "Clone"**, which starts again from nothing (`RunDashboard.tsx:1026`). *High.*
- **Change requests, the likely second use, rest on one benchmark family** (9 runs). The user's own path, the button
  on a delivered run and then a second change, has no run behind it. *High.*
- **Operator surfaces are visible to everyone** (the switch registry, Compare, Controls, Health), and words such as
  "work order", "known defects" and "with cuts" reach the user. *Medium.*
- **UI tests:** 55 test files for 79 components, no browser end-to-end test. 117 API routes, about 59 used by the UI;
  `runs.py` is 2,929 lines. *Medium.*

## 7. Generality

**Keep.** The pack layer (37 pack files, `plugins/seed.py`, the language table, `pack_conformance.py`). The ratchet
test on stack words outside `stacks/`. Capacity taken from what the server reports. Engine names appear in 61 lines of
25 files, and in my sample every one is a comment or an explanation, not a branch.

**Wrong.**

- **Stack knowledge is still spread through general code, and the ratchet has not moved.** The baseline is 1,465 lines
  in 113 files, written 12-12 and never lowered. `tools/sandbox.py` holds 282 such lines and
  `analysis/integration_checks.py` 243. The test-runner output reader lists fourteen runner formats in shared code;
  each new language is an edit to the core, not a pack. *Medium.*
- **The JavaScript pack is 4,403 lines**, larger than most of the core; packs differ greatly in depth. *Low.*
- **Coverage is broad on paper and thin in runs.** Of the last 400 runs, the eight families in Java, Go, Ruby, PHP,
  C#, Rust and two further frameworks had 6 to 11 runs each; every one is the same notes API. A language's first
  different product is untested. *Medium.*
- **Model names appear in ten general files** (`models/registry.py`, `sampling_modes.py`, `agents/thinking.py` and
  others). Whether any is a special case rather than a table entry I did not verify. *Low.*

## 8. Security and safety

**Keep.** Authentication (bcrypt, a refused weak signing secret, token versions, three roles). Every run route checks
the tenant. Provider keys are write-only and encrypted. File tools resolve a path and then contain it. Uploads have an
allow-list and size limits. The preview runs each product in its own capability-dropped container on an internal
network with a signed, expiring address. Untrusted text is labelled and stripped of tool-call shapes. The container
mode of the sandbox (no network except installs, no capabilities, read-only root) is well designed.

**Wrong.**

- **Agent-written code can read the harness's secrets.** The live setting runs commands inside the worker container,
  not in a container of their own. The worker's first process holds the full environment and is readable by the same
  user: the token-signing secret, the admin password, the database address and the settings encryption key (checked
  read-only in the worker; no value printed). With those, a forged admin token or direct database access follows.
  *Critical.*
- **An orphaned Docker socket proxy is reachable from the worker.** `langchain-docker-proxy-1`, created 11-17, still
  answers on the compose network without authentication and allows container creation. The compose file's own comment
  says a create with a host mount passes. That is a route from agent-written code to the host. No create was
  attempted. *Critical.*
- **The command allow-list is guidance, not a boundary.** `python file.py`, `node file.js`, `npx` and `make` run
  whatever the agent wrote; the code's comments say so. All runs share one data folder under one user, so one user's
  run can read another's workspace, uploads and transcripts. New users join the admin's tenant by default. *Critical
  with outside users; acceptable for the owner alone.*
- **Installs get an open network with no outbound filter**, including in container mode. *High.*
- **The app listens on every interface over plain HTTP**; the production compose file (TLS) is not in use. *High.*
- **The operator password is committed** (`docs/HANDOVER.md:96`). *Medium; rotate before invitations.*
- **A brief or an uploaded file is instructions by design.** Labelling does not stop it reaching the three findings
  above. *High, and closed only by the boundary.*

## 9. The ten largest problems, ranked

Each fix is general: no language, framework, product or engine is named.

| # | Problem | Proposed fix | How to measure |
|---|---|---|---|
| 1 | **No sandbox boundary; secrets, host and other users' data reachable** (section 8) | Remove the orphan proxy now. Run every agent command in a per-run container that receives no harness environment and mounts only that run's workspace; route container creation through the body-checking broker already drafted in `deploy/`. One workspace root per tenant. Filter outbound traffic to package registries. Use the production compose file. Rotate every secret afterwards | A standing "escape" test set run inside the sandbox: read the first process's environment, reach the proxy, the database and another run's folder. All must fail, on every deploy |
| 2 | **Medium briefs never finish** (section 6) | Build on green: a walking skeleton that passes first, then one small slice at a time, each locked only when green (the chained-parts switch is the start). No sprint accepted with deferred criteria. Budgets scaled from the measured brief. Two medium briefs with hidden tests | Hidden score on the two medium rigs (today: none exists); share of criteria delivered; hours per run. Give a fixed fifth of capacity |
| 3 | **The operation lives in a chat session** (section 5) | A host service, independent of any session: every few minutes check model readiness, disk, memory and each run's last activity; resume what is safe; notify the owner otherwise. Add products and transcripts to the backup and encrypt it | Mean orphan gap a run (34 minutes today) under 5; incidents first seen by the service, not the session; nightly restore check includes one product |
| 4 | **The fix loop cannot converge: code only grows, prose is read by pattern** (section 2) | A deletion rule per bundle: net lines must fall until `src/` is under the agreed 180,000. Replace prose reading with structured replies and tool results where the model already supports them; a reader that cannot apply becomes a counted event, not a new pattern | Lines in `src/`; `re.compile` count; fix rows a day (6-27 today); "rules that could not apply" per run |
| 5 | **The second pass is longer than the first and mostly closes nothing** (section 4) | A fix visit starts only from one failing check and ends when it passes or a fixed budget is spent. Stop the rounds when two rounds change no test's state. Record a source and an outcome for every fix minute | Second-pass minutes (58); fix minutes with no outcome (10.6 a run); test rounds at 8 or more (24% of runs) |
| 6 | **The specification is oversized and the design review is overridden** (sections 2-4) | Size the specification to the brief: an output budget per criterion, and only what the brief or a chosen interface needs. A design-review finding either blocks with a check or is a note; escalation becomes rare | Architect output tokens (146,000 median); runs with an escalation stage (70%, target under 10%); tokens per accepted criterion (47,000); hidden marks must not fall |
| 7 | **The suite gives more confidence than protection** (section 5) | Three whole-graph tests with a scripted model (a clean run, a fix loop, an escalation), replayed from captured transcripts. Fold wording tests into one table-driven test per stage. Run CI on the working branch with the coverage floor | Regressions first seen in a live run, per week; time from a break to its detection; suite size falling while that count does not rise |
| 8 | **Mechanisms that cannot be seen acting** (section 2) | Every mechanism records "reached" and "fired". One with no firing in 300 runs is deleted with its code; one always on loses its switch | Switches with no firing record (89), target 0; switch count |
| 9 | **The first-user path is operator-shaped** (section 6) | A new-run form of three fields with the rest under "advanced"; paid options off by default and confirmed; an interrupted run resumes from its last checkpoint; operator pages hidden from users; a change-request benchmark for every family, driven through the UI path; one browser end-to-end test | A scripted first-user journey passes in a browser; change-request pass rate across families (one family today); inputs on the form (25) |
| 10 | **Stack knowledge in shared code** (section 7) | Move runner-output formats and command tables into pack declarations; lower the ratchet baseline in every bundle; add a second, different product for each non-default language | The baseline (1,465 lines, 113 files); first-run success of a language's second product |

Order. Item 1 before any invitation; its first step (removing the proxy) takes minutes. Item 3 this week, since it
needs no runs. Items 5, 6 and 8 fit the plateau review's frozen two-arm method as efficiency arms. Items 2 and 9
decide whether the product is usable outside the benchmark. Items 4, 7 and 10 are standing rules for every bundle.

## 10. What I did not verify

- The security checks were made read-only inside the running worker; no exploit was attempted. Whether transcripts
  hold secrets, and whether codebase seeding guards against requests to internal addresses, were not checked.
- The 89 switches with no firing record are a telemetry finding. I did not establish which of them act.
- The prompt-text count is static constants only; the assembled prompt per stage was read from ledger shares and one
  run's `effects` report, not from transcripts.
- Stage shares come from the last 200 run records and include mixed-version runs.
- The escalation count (139 of 200) is of runs containing the stage; I did not split design escalations from others.
- Conflicts between prompt rules, and special cases behind the model names in general code, were not examined.
- Medium-run causes are as recorded in the reports named, not re-derived.
- The full test suite was not run; its figures are from `data/loop/suite.log` (12-22 16:28 JST).
- CI behaviour on the remote, total size of `data/`, and Docker's own disk use were not confirmed.
- The report file is written and not committed; committing is left to the main session.
