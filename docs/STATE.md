# State of the loop
The one file every session reads first (plan MF.6): what is live, what is running, the last runs, the next action.
At most 150 lines and 16,000 characters, rewritten, never appended. Updated in every commit that changes any of those;
the block below is written by `loop.sh state`. The map of all documents is `docs/README.md`; open work is
`docs/improvement-plan.md`; how the product works is `docs/PRODUCT.md`; how to run and test it is `docs/HANDOVER.md`;
decisions in force are `docs/owner-decisions.md`; old information is found through `docs/ARCHIVE.md`.
<!-- state:generated -->
**As of:** 12-20 09:07 JST (written by `loop.sh state`). Harness ff46f5ef committed; f86c07fb deployed (not the same).
**Live, and stopped in the last day:** run-d10d71e0 running at defect_fix_2_0; run-18929044 running at product_manager; run-5ab38803 running at advice_review_ui_ux; run-7443dc3b running at defect_fix_2_1; run-49e247fb running at acceptance_author_1; run-692ae03e running at technical_lead
**Last scored:** run-e90373a0 notes-api-js 9/9 (completed, handoff 1.0; scored 12-20 09:07 JST); run-a4ad40a5 numerals-lib 8/8 (completed, mixed, 45 active min, handoff 1.0; scored 12-20 08:22 JST); run-f7afbdbc notes-api-java 9/9 (completed, mixed, 126 active min, handoff 0.875; scored 12-20 07:39 JST).
<!-- /state:generated -->

## Live now
<!-- live:generated -->
| | |
|---|---|
| Phase | Release candidate `rc-rc9` at 967cdd06, cut 2026-12-05 12:56 JST (fixes to LF.2086). |
| Models | Last scored run on `Qwen4 35B A3B GSQ-RCO` at `host.docker.internal:2001`; the server named itself `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`. |
| Harness | ff46f5ef committed; f86c07fb deployed (not the same); the fix log's latest row LF.2314. |
| Runs | 6 live: run-d10d71e0 running at defect_fix_2_0; run-18929044 running at product_manager; run-5ab38803 running at advice_review_ui_ux; run-7443dc3b running at defect_fix_2_1; run-49e247fb running at acceptance_author_1; run-692ae03e running at technical_lead. |
| Switches | 56 fixes built in (always on); 96 optional switches in 23 groups, 52 on by default (`docs/measuring.md`, `loop.sh measuring`); none past its review day. |
| Operations | At most 6 runs at once (the worker's `MAX_CONCURRENT_RUNS`). |
| Suites | `suite` green on 8be86e96 (dirty tree, 2026-12-20 08:56 JST); `suite-production` green on 8be86e96 (dirty tree, 2026-12-20 09:00 JST). |
<!-- /live:generated -->

Kept by hand (the table above is written by `loop.sh state`):
- Phase: LAUNCH PLAN accepted 12-02 (first users 12-10 / 12-15; 12-15 not reachable on the current criteria, owner to decide).
- Count, restarted on 15fb1e8 (FRONTIER=false): 24 of 24 clean runs counted: notes-api 3, csvsum-cli 3, wordstats-cli 3 (one with cuts), shortlinks-api 3, textkit-lib 3, tasks-api 3 (one with cuts), notes-api-js 3, bookmarks-py 3 (one with cuts). Held-out so far (strict gate unreachable): delivered 17 of 23 runs: reading-list 1 and 2, hours-cli 1, 2, 4 and 5, reading-list 3 (with known defects), expenses-api 2 and 4, pantry-api 2, 3 and 4, web-todo 3, notes-api-hono 1, 2 and 3; not delivered: expenses-api 1 and pantry-api 1 (false alarms, fixed), web-todo 1 (red unit test), web-todo 2 (over budget; LF.2185 too late), web-todo 4 (false alarm, LF.2189), web-todo 5 (10/10 but README `npm start` with no start script; LF.2194), web-todo 6 (10/10; replay false alarm on a fixed-port server, LF.2197 in progress). Since LF.2185: web-todo 3, expenses-api 3; hours-cli 3 not delivered (LF.2186; hours-cli 4 delivered).
- **Qualification batch 1 (done 12-18 07:25 JST, frozen 78e00d5a; result `reports/batches/2026-12-18-qualification-batch-1-result.md`):** 50 starts, all scored. Q1 94% pass, Q2 94% pass, Q3 4 silent losses (8%) pass at the limit, Q4 2 disputed holds pass at the limit, **Q5 18 of 25 briefs (72%) fails by one**, Q6 11 of 14 pass at the limit, Q7 pass, Q8 p90 117 min pass, **Q9 not met as built** (notes uncapped). Stop rule: one fix bundle (at most five items) and one repeat on new first-contact briefs; go/no-go is the owner's on 12-20. The owner's hosted medium run run-cbe97dcc failed 13:37 12-17 ($67.40 of $95); owner decision: resume it on Sonnet after the bundle is deployed.
- Release gate (owner 12-13: evidence first): default-allow built 12-16 (LF.2203, LF.2263, LF.2264), not deployed (`reports/audits/2026-12-13-gate-replay-evidence.md`).
- New offline tools: `loop.sh scorecard`, `loop.sh gate-replay`, `scripts/loop/pack_conformance.py`, a ratchet on stack tokens outside `stacks/`. Root causes: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`.
- Owner 12-19: keep six runs live (refill a freed slot at once).
- **12-19 scored on `:2001`** (hidden / quality; most mixed by same-day deploys; `reports/product-reviews/2026-12-19-*.md`):
  - Delivered: fullstack-bookmarks 8/8, 7/7; fullstack-bookmarks-py 8/8, 7/7 (suite caught 2 of 12 changes); shortlinks-api 8/8, 4/4; csvsum-cli 9/9, 6/6 (suite 4 of 12); notes-api-go, -ruby and -js 9/9, 8/8; notes-api-java 9/9, 8/8 (12 defects open); isbn-lib 9/9, 6/6; numerals-lib 8/8, 6/6; recipescale-cli 9/9, 4/4; tasks-api 10/10, 7/7 and notes-api-php 9/9, 8/8 with known defects.
  - Not delivered: textkit-lib 7/8, 5/7, honest (LF.2295); roombook-api 10/10, 5/5 (under-claim).
  - **Silent loss:** web-todo 10/10, 5/6, an empty title stored on an edit (LF.2296, LF.2298).
  - Earlier, clean on 0aedd58c: wordstats-cli 8/8, hours-cli 9/9 (cuts), notes-api-hono 9/9, polls-api 8/9 (**silent loss**, LF.2290; left the held-out set, a new brief is owed).
- 12-19 21:00-23:30: 9 runs scored, all mixed (reviews `reports/product-reviews/2026-12-19-*.md`): all hidden tests pass in 8 (reading-list, openhours, pantry, dupes, guestbook, splitbill, accesslog, league);
  signups-api 0/10, **silent loss** (the start file ran the system's Python; fixed, LF.2303). Filed from them: plan section 3.3.
- Deploys 12-19/20: LF.2290-2306; the latest is d4a48a13 (12-20 about 02:23 JST, live runs resumed).
- Recurring: suites locked with review holes still open.
- The model server on :2001 is restarted after a crash with the owner's command (`owner-decisions.md`); its prompt cache grows until about 4 GB is free, so no suite below 12 GB.
- Hosted medium run run-cbe97dcc: stopped by provider credit 08:52 JST, pin on Sonnet kept, resume after funds (owner). Model served at :2001 (engine 'citron', 8 slots, 2 replicas; a stable cache key or none hits, a fresh key per request does not); the testing runs on it.
- Found: a textkit stub reached 9 runs of other products through the old library entries.
- Filed: `SWITCHES_OFF` accepts a built-in switch name and ignores it (a falsely labelled off arm; refuse it in `loop.sh bench` and the start API); `ON_BY_DEFAULT = False` in `verify_after_write` misleads (it is built in, on since LF.439); the concurrency probe is to re-run when no run is live; silent-edge options 1-5 in `reports/audits/2026-12-18-silent-edge-loss.md`.
- Models: build model only (`FRONTIER=false`: the settings name a hosted judgement model, not used by the loop); per-request sessions (`.env` MODEL_SESSION_SCOPE=request).
- Operations: nightly backups (`loop.sh backup --check`); parallel execution mode; batch audit cron every 15 minutes; weekly scorecard Tuesdays, Fable review every 4 weeks.
- 12-19 23:38-23:49 JST (owner): all six runs paused at stage boundaries, `loop.sh diagnose --again --deep`, all resumed. Tools, edits and reply salvage pass (a structured answer offered 2/3); no guidance lines needed; measured cap 2 requests at once, so each of six runs sends 1 (in force since 21:17 by the run-start probe).
- 12-19 23:50 to 12-20 03:47: 13 runs scored (`reports/product-reviews/2026-12-19-*.md`, `2026-12-20-*.md`): every hidden and quality test passes, no silent
  loss; known defects in web-todo-react and notes-api-falcon, cuts in notes-api-rust; most mixed versions. The locked suites are the weak part (several caught
  only 5-7 of 12 deliberate changes, expenses-api 2 of 12).
- 12-20 04:00-07:08 JST, all delivered and passing every hidden and quality test: hours-cli, notes-api-stale-knowledge, isbn-lib 9/9, csvsum-cli 9/9,
  shortlinks-api 8/8, notes-api-go 9/9, roombook-api 10/10 (mixed versions). web-todo failed (LF.2307). LF.2307-2309 deployed (4bd3b538).
- 12-20 07:23 JST: bookmarks-py failed at 14 of 16, both failing tests faulty (LF.2312). Committed, not yet deployed: LF.2310, LF.2311 (oversized design
  revisions failed and spec stages ran over an hour). Deploy once runs leave the specification stage. Six live: notes-api java/js/php/ruby, tasks-api, numerals-lib.
- 12-20 07:42 JST: notes-api-java 9/9, 8/8, delivered (mixed; mutation 12 of 12). recipescale-cli started. LF.2312 committed (9053f70a). Six live: notes-api js/php/ruby, tasks-api, numerals-lib, recipescale-cli.
- 12-20 07:55 JST: LF.2310-2312 live (built f86c07f); all six runs paused and resumed (tasks-api was on its last specification attempt with another oversized revision).
- 12-20 08:08 JST: LF.2311 works on tasks-api: its revision was written in turn, every reply under the cap (largest 16,838 tokens). No suite fell without a code change. Six live, none finished.
- 12-20 08:24 JST: numerals-lib 8/8, 6/6, delivered with known defects (mixed; mutation 9 of 9). fullstack-reading-list started. Six live: notes-api js/php/ruby, tasks-api, recipescale-cli, fullstack-reading-list.
- 12-20 08:41 JST: LF.2313 (a unit defect a failing criterion shares rewrites the product, not tests), from notes-api-js: its test-only rewrites could not fix it; the best attempt was put back (13/13). Not yet deployed; goes at the next gap.
- 12-20 08:54 JST: LF.2314 (PHP pack says how to make Slim log the exception), from notes-api-php (does not start; re-planned). Held with LF.2313. recipescale-cli escalated at 17/17 acceptance with unit failures.
- 12-20 09:20 JST: LF.2313-2314 live (ff46f5ef, all runs resumed). notes-api-js 9/9, 8/8, with cuts (mixed; mutation 6 of 12). pantry-api and openhours-lib started; recipescale-cli finished, scoring.
- Deployed 12-20: LF.2304 (a page-check finding was closed on a criterion's passing tests), LF.2305 (specifications told a list or object in a text field
  is refused; 14 of 18 had said accepted; measure on new runs), LF.2306 (a command line naming the product's own `package.json` command is run at release;
  watch for false broken-contract reports).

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
