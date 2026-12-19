# State of the loop
The one file every session reads first (plan MF.6): what is live, what is running, the last runs, the next action.
At most 150 lines and 16,000 characters, rewritten, never appended. Updated in every commit that changes any of those;
the block below is written by `loop.sh state`. The map of all documents is `docs/README.md`; open work is
`docs/improvement-plan.md`; how the product works is `docs/PRODUCT.md`; how to run and test it is `docs/HANDOVER.md`;
decisions in force are `docs/owner-decisions.md`; old information is found through `docs/ARCHIVE.md`.
<!-- state:generated -->
**As of:** 12-19 19:55 JST (written by `loop.sh state`). Harness 57f443fb committed; e9d74bee deployed (not the same).
**Live, and stopped in the last day:** run-b9ef84bb running at acceptance_author_0; run-dde749b5 running at defect_fix_1_1; run-b30c9405 running at tools_models; run-c7d418cd running at principal_architect; run-d911865c running at principal_architect; run-479e4c26 running at defect_remediation
**Last scored:** run-7df1fd51 notes-api-php 9/9 (completed, mixed, 146 active min, handoff 1.0; scored 12-19 19:51 JST); run-3cc81a40 isbn-lib 9/9 (completed, mixed, 55 active min, handoff 1.0; scored 12-19 19:47 JST); run-5e008647 tasks-api 10/10 (completed, mixed, 139 active min, handoff 1.0; scored 12-19 19:43 JST).
<!-- /state:generated -->

## Live now
<!-- live:generated -->
| | |
|---|---|
| Phase | Release candidate `rc-rc9` at 967cdd06, cut 2026-12-05 12:56 JST (fixes to LF.2086). |
| Models | Last scored run on `Qwen4 35B A3B GSQ-RCO` at `host.docker.internal:2001`; the server named itself `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`. |
| Harness | 57f443fb committed; e9d74bee deployed (not the same); the fix log's latest row LF.2299. |
| Runs | 6 live: run-b9ef84bb running at acceptance_author_0; run-dde749b5 running at defect_fix_1_1; run-b30c9405 running at tools_models; run-c7d418cd running at principal_architect; run-d911865c running at principal_architect; run-479e4c26 running at defect_remediation. |
| Switches | 56 fixes built in (always on); 96 optional switches in 23 groups, 52 on by default (`docs/measuring.md`, `loop.sh measuring`); none past its review day. |
| Operations | At most 6 runs at once (the worker's `MAX_CONCURRENT_RUNS`). |
| Suites | `suite` green on e9d74bee (clean tree, 2026-12-19 19:05 JST); `suite-production` green on e9d74bee (clean tree, 2026-12-19 19:07 JST). |
<!-- /live:generated -->

Kept by hand (the table above is written by `loop.sh state`):
- Phase: LAUNCH PLAN accepted 12-02 (first users 12-10 / 12-15; 12-15 not reachable on the current criteria, owner to decide).
- Count, restarted on 15fb1e8 (FRONTIER=false): 24 of 24 clean runs counted: notes-api 3, csvsum-cli 3, wordstats-cli 3 (one with cuts), shortlinks-api 3, textkit-lib 3, tasks-api 3 (one with cuts), notes-api-js 3, bookmarks-py 3 (one with cuts). Held-out so far (strict gate unreachable): delivered 17 of 23 runs: reading-list 1 and 2, hours-cli 1, 2, 4 and 5, reading-list 3 (with known defects), expenses-api 2 and 4, pantry-api 2, 3 and 4, web-todo 3, notes-api-hono 1, 2 and 3; not delivered: expenses-api 1 and pantry-api 1 (false alarms, fixed), web-todo 1 (red unit test), web-todo 2 (over budget; LF.2185 too late), web-todo 4 (false alarm, LF.2189), web-todo 5 (10/10 but README `npm start` with no start script; LF.2194), web-todo 6 (10/10; replay false alarm on a fixed-port server, LF.2197 in progress). Since LF.2185: web-todo 3, expenses-api 3; hours-cli 3 not delivered (LF.2186; hours-cli 4 delivered).
- **Qualification batch 1 (done 12-18 07:25 JST, frozen 78e00d5a; result `reports/batches/2026-12-18-qualification-batch-1-result.md`):** 50 starts, all scored. Q1 94% pass, Q2 94% pass, Q3 4 silent losses (8%) pass at the limit, Q4 2 disputed holds pass at the limit, **Q5 18 of 25 briefs (72%) fails by one**, Q6 11 of 14 pass at the limit, Q7 pass, Q8 p90 117 min pass, **Q9 not met as built** (notes uncapped). Stop rule: one fix bundle (at most five items) and one repeat on new first-contact briefs; go/no-go is the owner's on 12-20. The owner's hosted medium run run-cbe97dcc failed 13:37 12-17 ($67.40 of $95); owner decision: resume it on Sonnet after the bundle is deployed.
- Release gate (owner 12-13: evidence first): default-allow built 12-16 (LF.2203, LF.2263, LF.2264), not deployed (`reports/audits/2026-12-13-gate-replay-evidence.md`).
- New offline tools: `loop.sh scorecard`, `loop.sh gate-replay`, `scripts/loop/pack_conformance.py`, a ratchet on stack tokens outside `stacks/`. Root causes: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`.
- Owner 12-19: keep six runs live (refill at once). Paused 11:43; resumed about 15:10 JST after deploying 60c0ce2b, so all six are mixed: web-todo (a43e9025), shortlinks-api (283d290e), fullstack-bookmarks-py (dcd002fe), csvsum-cli (d0315d4e), textkit-lib (c29bca7d), fullstack-bookmarks (703c86c2). Runs started after this are clean.
- Deployed 60c0ce2b (12-19 about 15:10 JST; both suites green, 19271 passed): LF.2290 (a list the brief names no key for is answered as the array), LF.2291 (a suite ended at its time limit says so). The build took 185 s: the image cache had been cleared.
- 12-19 scored on 0aedd58c, all clean: wordstats-cli 8/8, hours-cli 9/9 (with cuts), notes-api-hono 9/9, polls-api 8/9 (**silent loss**, fixed by LF.2290; left the held-out set, a new brief is owed). Before the 09:39 deploy, mixed: reading-list 10/10, stale-knowledge 9/9, tasks-api-change 15/15; hono failed on an unfixable finding (9/9 hidden; LF.2288-2289). Reviews: `reports/product-reviews/2026-12-19-*.md`; earlier 12-19 and 12-18 results in the fix log and `reports/`.
- 12-19 15:57 JST: deployed cae608c3 (LF.2293) into five live runs, all resumed. textkit-lib (mixed) 7/8, 5/7, not deliverable, honest (`reports/product-reviews/2026-12-19-textkit-lib.md`): the harness's blank-value rule overrode the brief (LF.2295). LF.2294 and LF.2295 deployed 16:29. Slot refilled with notes-api-go (run-3f81fff8).
- 12-19 16:10 JST: fullstack-bookmarks-py (mixed) 8/8, 7/7, delivered, but its locked suite caught only 2 of 12 changes (`reports/product-reviews/2026-12-19-fullstack-bookmarks-py.md`). Slot refilled with notes-api-java (run-db74c58e).
- 12-19 16:29 JST: deployed 70c37cab (LF.2294 a type written with its field; LF.2295 a brief's own result for blank input beats the harness's refuse-empty rule; both suites green, 19302 passed). All six live runs resumed, all mixed.
- 12-19 16:55 JST (both mixed, both delivered): shortlinks-api 8/8, 4/4; csvsum-cli 9/9, 6/6, though its locked suite caught only 4 of 12 changes. Slots refilled with tasks-api (run-5e008647) and notes-api-ruby (run-f8cd4687).
- 12-19 17:30 JST: web-todo (mixed) 10/10 hidden, 5/6 quality, **silent loss**: an edit to an empty title is stored (`reports/product-reviews/2026-12-19-web-todo.md`; LF.2296 being built). Slot refilled with notes-api-php (run-7df1fd51).
- 12-19 17:50 JST: notes-api-go (mixed) 9/9, 8/8, delivered; slot refilled with notes-api-js (run-afede88f). LF.2296 (a required value stays required when changed) merged, suites green (19318), deployed 17:57; all six live runs resumed, mixed.
- 12-19 18:25 JST: notes-api-ruby (mixed) 9/9, 8/8, delivered; slot refilled with fullstack-reading-list (run-479e4c26, clean on a5e12217).
- 12-19 18:40 JST: notes-api-java (mixed) 9/9, 8/8, delivered with 12 defects left open; slot refilled with isbn-lib (run-3cc81a40).
- 12-19 19:02 JST: deployed 27ddf04e (LF.2297) at 18:56. roombook-api (mixed) 10/10, 5/5 but 'not deliverable'; notes-api-js (mixed) 9/9, 8/8, delivered. Slots refilled with openhours-lib (run-b9ef84bb) and recipescale-cli (run-dde749b5). LF.2298 (LF.2296 reads the notes briefs' wording) committed; deploy it before the next refill.
- 12-19 19:50 JST: deployed e9d74bee (LF.2298). tasks-api (mixed) 10/10, 7/7, known defects; isbn-lib (mixed) 9/9, 6/6, delivered. Slots refilled with guestbook-app (run-d911865c) and numerals-lib (run-c7d418cd), both clean.
- 12-19 19:57 JST: notes-api-php (mixed) 9/9, 8/8, known defects; slot refilled with pantry-api (run-b30c9405). LF.2299 (lock files are never drafted) committed; suites running; deploy at the next run boundary.
- The model server on :2001 is restarted after a crash with the owner's command (`owner-decisions.md`); its prompt cache grows until about 4 GB is free, so no suite below 12 GB.
- Hosted medium run run-cbe97dcc: stopped by provider credit 08:52 JST, pin on Sonnet kept, resume after funds (owner). Model now served at :2001 (engine 'citron', 8 slots, 2 replicas; stable or no cache key hit 4 of 4, a fresh key per request 0 of 4); the four-run testing runs on it (26672a3a, 12-18: textkit-lib delivered 8/8, 7/7, cache 62%; web-todo delivered 10/10, 6/6; polls-api 8/9 not_deliverable, an honest hold (an empty vote option answered 409, one hidden test lost, no silent loss)
- 12-19 15:22 JST: fullstack-bookmarks (mixed) 8/8, 7/7, delivered (`reports/product-reviews/2026-12-19-fullstack-bookmarks.md`); slot refilled with roombook-api (run-77a8c05d). Recurring: suites locked with review holes still open (bookmarks, tasks-api-change).
- Found: a textkit stub reached 9 runs of other products through the old library entries.
- Filed: `SWITCHES_OFF` accepts a built-in switch name and ignores it (a falsely labelled off arm; refuse it in `loop.sh bench` and the start API); `ON_BY_DEFAULT = False` in `verify_after_write` misleads (it is built in, on since LF.439); the concurrency probe is to re-run when no run is live; silent-edge options 1-5 in `reports/audits/2026-12-18-silent-edge-loss.md`.
- Models: build model only (`FRONTIER=false`: the settings name a hosted judgement model, not used by the loop); per-request sessions (`.env` MODEL_SESSION_SCOPE=request).
- Operations: nightly backups (`loop.sh backup --check`); parallel execution mode; batch audit cron every 15 minutes; weekly scorecard Tuesdays, Fable review every 4 weeks.

## Off until measured
BATCH_ACCEPTANCE_AUTHOR (web tools are on since 11-23, measured from there). Hosted-model
runs only when the owner starts them. Everything under measurement: `docs/improvement-plan.md` section 2.

## The last three runs (12-16, Batch 9 on 4782c9e4, hidden / quality; local model)
Earlier runs: `reports/batches/2026-12-13-batch-1.md`, `reports/audits/2026-11-30-measure-batch.md`, `reports/product-reviews/`.
- **Batch 9 (14 scored, all full hidden marks, 13 delivered):** pantry-api 9 10/10 (quality 5/6: an invalid best-before date accepted, silent), tasks-api 11 10/10 (handoff 0.875: README named no setting, LF.2261), wordstats-cli 8/8 falsely held (usage synopsis `FILE` vs `file`, LF.2262), notes-api-php 4, notes-api-go 16, notes-api-ruby, textkit-lib, openhours-lib 4 all delivered; notes-api-java 16 FAILED (a Boot 4.0.0 pom with Boot 3 starter names: no jar).
- Every local family has scored full hidden marks; the open risks are the release gate and the medium brief (`reports/reviews/2026-12-16-fable-launch-readiness-review.md`).

## Next actions
0c. **Launch path (Fable review 12-16, accepted in part; owner answers on R1-R9 pending):** stop gate point fixes; built, not deployed: LF.2261 (README names settings), LF.2262 (usage synopsis), LF.2203 (contract and README-start gaps are known defects, merged from its branch), LF.2263 (final brief check is a known defect), LF.2264 (default-allow: only listed run-backed gaps block; replay: blocked 171 -> 71, false alarms 120 -> 39). **Deployed 12-16 23:41 JST at 78e00d5a (both suites green on b1323bf0; no run live; verified in the worker).** Next: freeze 78e00d5a, qualification batch of 40 starts (12-18/19, criteria Q1-Q9 in the review), go/no-go 12-20, first invited users 12-22; the medium run (`tests/brief_medium.md`) after the batch as exploration.
   Deployed so far: 78e00d5a (LF.2204-2264); Batch 9 was frozen on 4782c9e4. Still filed: openhours `next_opening` window, a stage answering in prose (2 of 3), pantry date edge (1), Java pom without the pack (1), HTTP/page contract lines, unit-test rewrite cycles.
0a. Older items (HK plan deployed 11-25, owner 11-25 thorough delivery, medium 3 and 4) are in git history (this file before 12-15) and `reports/product-reviews/`; still open for the owner: a GitHub token; the failed medium run-9e390449 is not resumed without the owner's word.
1. Score the live runs when they finish (full run id), update this file, write the end-of-run review to `reports/product-reviews/`,
   start the next family on each port through the gated start (`ready` must print ALL READY).
2. Internet lookups: WL.3-WL.7 built (`WEB_LOOKUP_WHEN_STUCK`, `WEB_TOOLS_AFTER_TWO_FAILED_FIXES` off, measured per run)
   (`docs/improvement-plan.md` 3.1). Owner action: enter a free Stack Apps key and a no-scope GitHub token on /admin (Lookup keys); a paid key optional.
   Web tools ON for every run (owner 2026-11-23: `WEB_LOOKUP_WHEN_STUCK`, `WEB_TOOLS_OFFERED`, `WEB_TOOLS_AFTER_TWO_FAILED_FIXES`, new-run form default "always"); measured from here, medium and high briefs not counted.
3. Workspace view: WS.1-WS.5 and WS.7 built (LF.1164-1181); next WS.6 take over (last, a service, measured): `docs/improvement-plan.md` 3.2.
   Preview: the second real-Docker trial passed; next a supervised trial with `PRODUCT_PREVIEW` on.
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
