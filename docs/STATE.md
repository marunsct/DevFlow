# State of the loop
The one file every session reads first (plan MF.6): what is live, what is running, the last runs, the next action.
At most 150 lines and 16,000 characters, rewritten, never appended. Updated in every commit that changes any of those;
the block below is written by `loop.sh state`. The map of all documents is `docs/README.md`; open work is
`docs/improvement-plan.md`; how the product works is `docs/PRODUCT.md`; how to run and test it is `docs/HANDOVER.md`;
decisions in force are `docs/owner-decisions.md`; old information is found through `docs/ARCHIVE.md`.
<!-- state:generated -->
**As of:** 12-16 12:37 JST (written by `loop.sh state`). Harness efdad015 committed; 9b1c2b0b deployed (not the same).
**Live, and stopped in the last day:** run-40c4e04b failed at product_manager; run-0ec816f8 failed at failed; run-5b13190f failed at acceptance_author_0
**Last scored:** run-7790f691 countdown-page 10/10 (completed, handoff 1.0; scored 12-16 12:37 JST); run-19bf0437 wordstats-cli 8/8 (completed, 31 active min, handoff 1.0; scored 12-16 12:36 JST); run-998d4abc textkit-lib 8/8 (completed, 24 active min, handoff 1.0; scored 12-16 11:52 JST).
<!-- /state:generated -->

## Live now
<!-- live:generated -->
| | |
|---|---|
| Phase | Release candidate `rc-rc9` at 967cdd06, cut 2026-12-05 12:56 JST (fixes to LF.2086). |
| Models | Last scored run on `Qwen4 35B A3B GSQ-RCO` at `host.docker.internal:4001`; the server named itself `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`. |
| Harness | efdad015 committed; 9b1c2b0b deployed (not the same); the fix log's latest row LF.2259. |
| Runs | 3 live: run-40c4e04b failed at product_manager; run-0ec816f8 failed at failed; run-5b13190f failed at acceptance_author_0. |
| Switches | 56 fixes built in (always on); 96 optional switches in 23 groups, 52 on by default (`docs/measuring.md`, `loop.sh measuring`); none past its review day. |
| Operations | At most 2 runs at once (the worker's `MAX_CONCURRENT_RUNS`). |
| Suites | `suite` green on cdde1afc (dirty tree, 2026-12-16 11:16 JST); `suite-production` green on cdde1afc (dirty tree, 2026-12-16 11:18 JST). |
<!-- /live:generated -->

Kept by hand (the table above is written by `loop.sh state`):
- Phase: LAUNCH PLAN accepted 12-02 (first users 12-10 / 12-15; 12-15 not reachable on the current criteria, owner to decide).
- Count, restarted on 15fb1e8 (FRONTIER=false): 24 of 24 clean runs counted: notes-api 3, csvsum-cli 3, wordstats-cli 3 (one with cuts), shortlinks-api 3, textkit-lib 3, tasks-api 3 (one with cuts), notes-api-js 3, bookmarks-py 3 (one with cuts). Held-out so far (strict gate unreachable): delivered 17 of 23 runs: reading-list 1 and 2, hours-cli 1, 2, 4 and 5, reading-list 3 (with known defects), expenses-api 2 and 4, pantry-api 2, 3 and 4, web-todo 3, notes-api-hono 1, 2 and 3; not delivered: expenses-api 1 and pantry-api 1 (false alarms, fixed), web-todo 1 (red unit test), web-todo 2 (over budget; LF.2185 too late), web-todo 4 (false alarm, LF.2189), web-todo 5 (10/10 but README `npm start` with no start script; LF.2194), web-todo 6 (10/10; replay false alarm on a fixed-port server, LF.2197 in progress). Since LF.2185: web-todo 3, expenses-api 3; hours-cli 3 not delivered (LF.2186; hours-cli 4 delivered).
- **Frozen batch 1 since 12-13 15:25 JST** (`reports/batches/2026-12-13-batch-1.md`): 26 runs on ec5bffca; no deploy but for a harness crash; a fault is fixed only after two runs of two families; held-out means never fixed against (none in batch 1).
- Release gate (owner 12-13: evidence first): after the batch the contract check and the README replay become notes, probes stay blocking (`reports/audits/2026-12-13-gate-replay-evidence.md`).
- New offline tools: `loop.sh scorecard`, `loop.sh gate-replay`, `scripts/loop/pack_conformance.py`, a ratchet on stack tokens outside `stacks/`. Root causes: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`.
- Last deployed ec5bffca (LF.2198-2201).
- Models: build model only (`FRONTIER=false`: the settings name a hosted judgement model, not used by the loop); per-request sessions (`.env` MODEL_SESSION_SCOPE=request).
- Operations: nightly backups (`loop.sh backup --check`); parallel execution mode; batch audit cron every 15 minutes; weekly scorecard Tuesdays, Fable review every 4 weeks.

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
0c. **Bundles deployed 12-15: 09:46 JST (5bc040c6; LF.2204-2241) and 20:41 JST (064d6e65; LF.2250-2252).** LF.2250-2252: a README file-layout
   row is never the start line; a line that forbids an action is no unbuilt feature; a service start ended by the probe's time limit is unchecked.
   Batch 3 (frozen on 5bc040c6, 15 scored runs: 14 at full hidden marks, 4 falsely held, 1 real loss): `reports/product-reviews/2026-12-15-batch3-fresh-frozen-5bc040c6.md`.
   **Deployed 12-16 00:45 JST (76558c23): LF.2253 (switch SPEC_BOUNDS_NOT_IN_THE_BRIEF), LF.2254, LF.2255 (a service with no start file is given one).** Batch 5 so far: dupes-cli 5 10/10 and hours-cli 9 9/9, both delivered, no false block.
   **Batches 6 and 7 (76558c23, 3b3028ad) done:** 15 scored runs, 14 at full hidden marks; one false hold (signups-api 5, LF.2256), one silent loss (textkit-lib 5, LF.2257), two rig misses fixed (openhours-lib 3, pantry-api 8), two failed runs (fullstack-reading-list 9: acceptance author gave prose, filed; countdown-page 4: planned-files check re-raised a deleted file and an existing CI file, LF.2258 and LF.2259). Review: `reports/product-reviews/2026-12-16-batches4-7-fix-and-confirm.md`.
   **Batch 8 (9b1c2b0b: LF.2257-2259) so far:** textkit-lib 6 8/8 delivered (whitespace edge held), wordstats-cli 6 8/8, countdown-page 5b 10/10 but falsely held (final brief check, delete vs Remove: LF.2260 built), countdown-page 5 failed at product_manager (prose, no structured reply; second of the class, filed).
   **Deploying LF.2260 (12:45 JST, no run live), then Batch 9 frozen on it:** notes-api, signups-api, dupes-cli, fullstack-reading-list, hours-cli, csvsum-cli.
   Still filed: openhours `next_opening` 8-day window, a leftover placeholder package at release, bookmarks-py page-load race in a locked test,
   .NET stack-trace reader gap, java `read_docs` Maven names, HTTP/page contract lines (159 of 174 remaining blocks), a refusal line that hangs.
0a. Older items (HK plan deployed 11-25, owner 11-25 thorough delivery, medium 3 and 4) are in git history (this file before 12-15) and `reports/product-reviews/`; still open for the owner: a GitHub token; the failed medium run-9e390449 is not resumed without the owner's word.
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
