# State of the loop
The one file every session reads first (plan MF.6): what is live, what is running, the last runs, the next action.
At most 150 lines and 16,000 characters, rewritten, never appended. Updated in every commit that changes any of those;
the block below is written by `loop.sh state`. The map of all documents is `docs/README.md`; open work is
`docs/improvement-plan.md`; how the product works is `docs/PRODUCT.md`; how to run and test it is `docs/HANDOVER.md`;
decisions in force are `docs/owner-decisions.md`; old information is found through `docs/ARCHIVE.md`.
<!-- state:generated -->
**As of:** 12-08 22:02 JST (written by `loop.sh state`). Harness 1b1cad5c committed; 0e1af37f deployed (not the same).
**Live, and stopped in the last day:** run-63d8a916 running at principal_architect
**Last scored:** run-dffe77ea fullstack-bookmarks 8/8 (completed, handoff 1.0; scored 12-08 22:02 JST); run-a7108b9d textkit-lib 8/8 (completed, 29 active min, handoff 1.0; scored 12-08 21:56 JST); run-1dbfb5ef tasks-api 10/10 (completed, 114 active min, handoff 1.0; scored 12-08 21:22 JST).
<!-- /state:generated -->

## Live now
| | |
|---|---|
| Phase | LAUNCH PLAN accepted 12-02 (first users 12-10 / 12-15; 12-15 not reachable on the current criteria, owner to decide). `rc-rc9` (967cdd0, LF.2083-2086) tagged 12-05 12:56 JST. `rc-rc8`: expenses-api and textkit-lib delivered; web-todo carried across the deploy (mixed). |
| Models | olla `host.docker.internal:4001/olla/openai/v1`, model `qwen3.6-35b-a3b` again (owner 11-27 afternoon; two llama.cpp servers, 2 slots each, 186k context per slot since 12-04 10:55 JST, 4 requests at once). Runs pinned to it, build model only (`FRONTIER=false`: the settings name a hosted judgement model, not used by the loop); per-request sessions (`.env` MODEL_SESSION_SCOPE=request). Not yet measured by the new diagnosis; inkling was (12:16 JST). |
| Harness | 967cdd0 deployed 12-05 12:54 JST (LF.2083-2086: byte-order-mark rule to the drafter and a probe that finds its command, a condition on another subject is not the field's rule). |
| Runs | Measure batch done 12-02 02:44 (`reports/audits/2026-11-30-measure-batch.md`): 26 of 28 passed all hidden tests; verdicts 24 right, 3 partly, 1 wrong. Re-runs on c44e388 done 12-02 05:20: notes-api 9/9, textkit-lib 8/8, notes-api-java 9/9 (7/8 edges). Owner's medium run-9e390449 ended failed 12-01 15:28 in sprint 3 (`reports/product-reviews/2026-12-01-medium-run.md`); not resumed - the owner decides. run-970c2cb6 (inkling) stays paused. Check `free -g` before heavy work. |
| Switches | 56 fixes built in (always on). 82 optional switches in 19 groups (`docs/measuring.md`), each declared in its module (LF.1772); `WEB_LOOKUP_WHEN_STUCK` and the web tools are on in compose (the model made no web call in the batch; the review says keep only harness-run lookups). Measure arms use `SWITCHES_OFF` per run. |
| Operations | Nightly backups (`loop.sh backup --check`). At most 2 runs, parallel execution mode (`.env` `MAX_CONCURRENT_RUNS=2`). Audit cron every 15 minutes (recreated 11-27 18:32 JST). |
| Suites | both green 12-08 16:31 JST on 3c479d65 + LF.2097 (18,001 passed; 5 host-browser tests skip). Deployed 0e1af37 at 17:24 JST (LF.2095, LF.2096, LF.2097). Scored 12-08 on qwen4: notes-api 5 (README line, LF.2095); hono 5 lost the blank-title edge (LF.2096); wordstats-cli 1 mixed, false alarm (LF.2097); hono 6 DELIVERED (counts); csvsum-cli 2 DELIVERED (mixed); web-todo-react 1 DELIVERED 10/10 (counts). FILED: the whitespace rule reached a CSV cell; web-todo-react 1 model_errors 5 (look into). Docker: pruned 43 GB inside the VM, Docker.raw stays 507 GB (compaction needs Docker stopped; owner's word). **HOLD (owner 12-08 22:10 JST, "do it between measured batches"): start NO new run until the preview trial is done.** Preview: `PRODUCT_PREVIEW=on` is applied (12-08 21:53 JST) but a preview needs the worker in container mode (`.env` has `in-container`, the mode every measured run used). Trial: when both live runs (bookmarks 2, notes-api-js 2) have finished and nothing is live: (1) `export COMPOSE_FILE=docker-compose.yml:docker-compose.override.yml:docker-compose.sandbox.yml; docker compose up -d worker docker-proxy`; (2) `POST /api/runs/<finished web run>/preview` with the operator login (web-todo-react 1 is run-642ade17-f940-46f2-bdae-578bdfe73201), check state, fetch through the proxy, stop; (3) unset COMPOSE_FILE, `docker compose up -d worker` back to in-container, verify `SANDBOX_EXECUTION_MODE=in-container` in the worker; (4) lift this hold and start two runs. Write the result to `reports/audits/`. qwen4 deliveries wholly on a current harness also: textkit-lib 2 (8/8, 7/7, LF.2094 confirmed). bookmarks 2 DELIVERED 8/8, 7/7 (counts). Live: RC notes-api-js 2 (21:56 JST, on 0e1af37, qwen4); one slot is held empty for the trial. |

## Off until measured
BATCH_ACCEPTANCE_AUTHOR (web tools are on since 11-23, measured from there). Hosted-model
runs only when the owner starts them. Everything under measurement: `docs/improvement-plan.md` section 2.

## The last three runs (11-20, hidden / quality; local model)
Earlier runs (11-22 and before): `reports/product-reviews/`, `reports/status-board/`, git history of this file.
- **Deployed 11-23/24:** LF.1227-LF.1256, each in `docs/archive/plans/fix-log.md`; the largest: builders and reviews on written code hold that code
  (LF.1232/1233/1236), the release probes sign in and read the contract from the criteria (LF.1242/1249), a fix round starts with its round's defects
  (LF.1244), full-stack packs carry their service's known errors (LF.1245), cannot-pass checks for own-record picks and whole-list counts (LF.1237/1246),
  a round-trip probe (LF.1254), `LONG_REASONING_BEFORE_A_READ` on and measured (LF.1238/1247), stale command containers stopped at worker start (LF.1250).
  Web tools on for every run (LF.1234, owner 11-23).
- **Bundle 1 of the scale review deployed 11-24 (LF.1257-1265, LF.1267):** the fix cursor, the time budget read inside the attempt,
  one cause from the first failing step, no closing on a claim, the step limit goes on from its checkpoint, unit tests kept where their runner
  collects them and a zero-test gate, no deferral past a foundation, due-only suite runs, a repair whose finding no longer holds settled.
- **Bundle 2 deployed 15:09 JST 11-24 (7aa2e97; LF.1266, LF.1268-1272):** a foundation smoke before the suite's failures are
  fixed, a limit the specification adds reconciled with the suite before the lock, the suite written and locked a sprint at a time
  (thorough runs and fast runs past 20 criteria), a fixer's request with fresh evidence sized to its defect and its last call kept for a
  write, a fix that stops the product repaired forward before a revert, progress read from where tests fail.
- **LF.1273 deployed 15:53 JST 11-24 (f8d644c):** a kept-when-empty probe - where the brief names the fields refused empty, the
  record's other text fields are kept when empty (the hidden deleted-twice test lost in 5 notes-api families on an empty body refused).
- **LF.1274 deployed 16:09 JST 11-24 (b34052a), LF.1275 16:15 (a29f64a):** one input budget per request - the rewrite path's fix request
  sized like the agent loop's; every other stage's memory cut behind `REQUEST_BUDGET_FOR_EVERY_STAGE` (off; `docs/measuring.md` M17,
  its would-be cuts recorded). LF.1275: a sentence limiting two routes limits each (the medium rerun's sign-ups were missed).
- **LF.1276-1277 deployed 16:55 JST 11-24 (1576e3b; the three Rust packs scaffold):** a run stopped mid-drafting or mid-rewrite ends the stage instead of leaving its
  files to the loop; every Rust pack has cargo choose the crate releases its toolchain builds (`.cargo/config.toml`,
  `incompatible-rust-versions = "fallback"`) - a likely root cause of Rust's 0/9: rustc 1.85 met crates needing 1.86-1.88.
- **LF.1278-1289 deployed 11-24 17:21-22:56 JST:** Rust pack faults answered (sqlx macros, crate exports from source), a forward repair may
  rewrite the start error's file, reviews, the lead and the suite author hold the files they judge (re-read loop, `reports/audits/2026-11-24-*`).
- Scored 2026-11-25: **notes-api-go 13 (9/9, 8/8; delivered, 63 min; a stuck lookup closed by the next fix, HK.4)**, **wordstats-cli 17 (6/8, 6/6; delivered - a false acceptance: "The 3" printed where the brief compares in lower case, LF.1317)**, **fullstack-bookmarks 15 (8/8, 7/7; delivered, 3 h 24 min - unit tests sharing one store, LF.1316)**, **tasks-api 24 (10/10, 7/7; delivered, 94 min; HK.6 advisories asked)**, **notes-api-java 12 (9/9, 8/8; not deliverable - 4 own unit tests failing, locked 15/16)**, **notes-api-csharp 16 (9/9, 8/8; delivered, 40 min - the first with stack facts; the empty-body probe asked 3)**, **notes-api-rust 4 (9/9, 7/8; delivered, 58 min - the second local Rust pass; a body limit the spec added, LF.1298)**.
- Scored 2026-11-24: **notes-api-hono 11 (9/9, 8/8; delivered, about 51 min active; the empty body kept - LF.1283 for the probe that asked nothing)**, **notes-api-rust 3 (9/9, 8/8; delivered, 74 min - the first local Rust pass, after LF.1277; three fixes reverted, LF.1282)**, **notes-api-rust 2 (0/9, 0/8; failed: never built - rustc 1.85 vs newer crates, then sqlx macros and three one-line faults, LF.1277-1279)**, **notes-api-js 1 (9/9, 7/8; delivered, 50 min, mixed; an empty body refused - the fifth family with that loss, LF.1273 building)**, **web-todo 6 (10/10, 6/6; delivered, 57 min, mixed; a unit test set aside, the sprint accepted at an escalation)**, **textkit-lib 9 (8/8, 7/7; delivered in 18 min)**, **notes-api-go 13 (9/9, 7/8; not deliverable: a false check finding kept a right suite in repair until the budget ran out - LF.1256/1267)**,
  **notes-api-java 11 (9/9, 8/8; delivered with cuts: AC-18; the :8888 server was down 6 h 47 min)**, **wordstats-cli 7 (6/8, 6/6; delivered, 36 min; "The 3" where words are compared in lower case - LF.1255)**,
  **notes-api-ruby 6 (9/9, 6/8; delivered, 72 min; delete-twice and a long body lost - LF.1254 building)**,
  **notes-api-php 12 (9/9, 7/8; not deliverable: a blank title answered 500, left open two attempts - LF.1252; 117 min)**,
  **fullstack-bookmarks 8 (8/8, 7/7; delivered, 66 min, mutation 0.73)**, **tasks-api 15 (10/10, 7/7; delivered, 3 h 7 min, mutation 0.36; the probes signed in and reached every write - LF.1242/1249)**,
  **web-todo-react 5 (10/10, 6/6; delivered, 66 min, mutation 0.58)**, **notes-api-csharp 15 (9/9, 8/8; delivered, 78 min, mutation 1.0; NU1202 from a lookup offering EF Core 11 on net8.0, LF.1248)**.
- Scored 2026-11-23 and earlier: in `reports/product-reviews/`.
- Every local family has scored full hidden marks; Rust first did on 11-24 (container 3) after four 0/9 runs.
- Each run's product review: `reports/product-reviews/`.

## Next actions
0a. **HK plan, all phases (owner 23:45 JST 11-24): built and deployed by 02:44 JST 11-25** - LF.1291-LF.1309 (HK.1-HK.12, KS.1-KS.7, the
   stale-knowledge trap family and replay fixtures); doubtful items behind switches, off (HK.7, HK.9, HK.10, `STUCK_LOOKUP_CONDENSED`,
   `WEB_TOOLS_BY_MEASURED_TIER`). Also LF.1310 (a tester's refused product change kept as its blocker). LF.1311
   (the brief's release line wins over a pack's pin) and LF.1313 (an editable install is not a package) deployed 03:20 JST; packs:
   java-spring-api and @4 scaffold, node-nest-api scaffolds, node-nest-api@12 does not (ESM; a 12 brief falls back to 11 and says so).
   LF.1312 (a unit test's stand-in hides a rule) deployed 04:29 JST; LF.1314 (a leading `NAME=value` answered plainly) and LF.1315 (sprints
   sized by work: at most 6 criteria, an empty or oversized sprint sent back once, then split) deployed 05:32; LF.1316 (unit tests that share
   one store shown the leaked records; actual values kept in the defect listing) deployed 07:56; LF.1317 (a group compared in a normal form
   is reported in it) deployed 09:05. Owner: a GitHub token.
0b. **Owner 11-25:** thorough delivery resolves every blocking/major/critical/high design finding before development (LF.1318, a person
   decides past 6 revisions, even on benchmark runs); review findings organised into waves A-E (`docs/improvement-plan.md` 3.0), A and B
   built 11-25. **Medium 3 (run-bc3cbd00) failed 10:27 JST** in sprint 3's suite authoring (no answer, no fallback; LF.1365 builds one),
   9 of 13 criteria, quality 31: `reports/product-reviews/2026-11-25-medium-3.md`. **Medium 4 live: run-32362f3b** (thorough, :1234,
   started 11:25 JST): design approved at review 6 (13:0x JST), all 17 gating findings resolved in the review rounds (DR-7 to DR-23),
   criteria 13 -> 16 (interface, migrations, Docker; DR-26), 3 sprints with every adopted item placed (2 declined). Watch: sprint 1
   carries 29 adopted items; PA.2/PA.12's reads in the later suite writers.
1. Score the live runs when they finish (full run id), update this file, write the end-of-run review to `reports/product-reviews/`,
   start the next family on each port through the gated start (`ready` must print ALL READY).
2. Internet lookups: WL.3-WL.7 built (`WEB_LOOKUP_WHEN_STUCK`, `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` off, measured per run)
   (`docs/improvement-plan.md` 3.1). Owner action: enter a free Stack Apps key and a no-scope GitHub token on /admin (Lookup keys); a paid key optional.
   Web tools ON for every run (owner 2026-11-23: `WEB_LOOKUP_WHEN_STUCK`, `WEB_TOOLS_OFFERED`, `WEB_TOOLS_AFTER_TWO_FAILED_FIXES`, new-run form default "always"); measured from here, medium and high briefs not counted.
3. Workspace view: WS.1-WS.5 and WS.7 built (LF.1164-1181); next WS.6 take over (last, a service, measured): `docs/improvement-plan.md` 3.2.
   Preview trials: the second real-Docker trial passed (`reports/audits/2026-11-20-preview-real-docker-trial.md`); next a supervised
   trial through the run page with `PRODUCT_PREVIEW` on.
4. Backlog (plan 3.3): stack-decision check
   for a database named as one engine "via" another; the restart re-read pattern; Rust routing (owner).
5. Per-role audit done (`reports/audits/2026-11-20-per-role-audit.md`); sure fixes deployed (LF.1176-1179), doubtful ones built behind
   switches (LF.1182) for a measuring pair. Open: the read guard returned an unchanged file in full after a notice (Java 4; check against history trimming).

## Rules that are never optional
`AGENTS.md`. In short: the model is the owner's (`loop.sh ready` must say ALL READY); fixes are stack-agnostic
(packs, `plugins/seed.py`, per-language tables); every fix has a test proven failing on the old code; both suites
green; commit and push after every change (`git push main harness-hardening-session`); no secrets printed; the
operator account only (`docs/HANDOVER.md`, "Accounts, access and the operator login"); times in JST; reports in
`reports/`; this file and `docs/PRODUCT.md` updated in the same commit as the change; nothing left uncommitted.
