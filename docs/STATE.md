# State of the loop
The one file every session reads first (plan MF.6): what is live, what is running, the last runs, the next action.
At most 150 lines and 16,000 characters, rewritten, never appended. Updated in every commit that changes any of those;
the block below is written by `loop.sh state`. The map of all documents is `docs/README.md`; open work is
`docs/improvement-plan.md`; how the product works is `docs/PRODUCT.md`; how to run and test it is `docs/HANDOVER.md`;
decisions in force are `docs/owner-decisions.md`; old information is found through `docs/ARCHIVE.md`.
<!-- state:generated -->
**As of:** 12-19 11:26 JST (written by `loop.sh state`). Harness 8402a794 committed; 0aedd58c deployed (not the same).
**Live, and stopped in the last day:** run-703c86c2 running at defect_remediation; run-cc964805 running at defect_fix_2_0; run-4666f1e5 running at release; run-c29bca7d running at principal_architect; run-a43e9025 running at acceptance_review; run-dcd002fe running at technical_lead
**Last scored:** run-6e7acae1 polls-api 8/9 (completed, FALSE ACCEPTANCE, 98 active min, handoff 1.0; scored 12-19 11:23 JST); run-bd68b115 wordstats-cli 8/8 (completed, 70 active min, handoff 1.0; scored 12-19 10:52 JST); run-66f43288 fullstack-reading-list 10/10 (completed, mixed, 75 active min, handoff 1.0; scored 12-19 09:42 JST).
<!-- /state:generated -->

## Live now
<!-- live:generated -->
| | |
|---|---|
| Phase | Release candidate `rc-rc9` at 967cdd06, cut 2026-12-05 12:56 JST (fixes to LF.2086). |
| Models | Last scored run on `Qwen4 35B A3B GSQ-RCO` at `host.docker.internal:2001`; the server named itself `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`. |
| Harness | 8402a794 committed; 0aedd58c deployed (not the same); the fix log's latest row LF.2290. |
| Runs | 6 live: run-703c86c2 running at defect_remediation; run-cc964805 running at defect_fix_2_0; run-4666f1e5 running at release; run-c29bca7d running at principal_architect; run-a43e9025 running at acceptance_review; run-dcd002fe running at technical_lead. |
| Switches | 56 fixes built in (always on); 96 optional switches in 23 groups, 52 on by default (`docs/measuring.md`, `loop.sh measuring`); none past its review day. |
| Operations | At most 6 runs at once (the worker's `MAX_CONCURRENT_RUNS`). |
| Suites | `suite` green on dce65baf (dirty tree, 2026-12-19 09:31 JST); `suite-production` green on dce65baf (dirty tree, 2026-12-19 09:34 JST). |
<!-- /live:generated -->

Kept by hand (the table above is written by `loop.sh state`):
- Phase: LAUNCH PLAN accepted 12-02 (first users 12-10 / 12-15; 12-15 not reachable on the current criteria, owner to decide).
- Count, restarted on 15fb1e8 (FRONTIER=false): 24 of 24 clean runs counted: notes-api 3, csvsum-cli 3, wordstats-cli 3 (one with cuts), shortlinks-api 3, textkit-lib 3, tasks-api 3 (one with cuts), notes-api-js 3, bookmarks-py 3 (one with cuts). Held-out so far (strict gate unreachable): delivered 17 of 23 runs: reading-list 1 and 2, hours-cli 1, 2, 4 and 5, reading-list 3 (with known defects), expenses-api 2 and 4, pantry-api 2, 3 and 4, web-todo 3, notes-api-hono 1, 2 and 3; not delivered: expenses-api 1 and pantry-api 1 (false alarms, fixed), web-todo 1 (red unit test), web-todo 2 (over budget; LF.2185 too late), web-todo 4 (false alarm, LF.2189), web-todo 5 (10/10 but README `npm start` with no start script; LF.2194), web-todo 6 (10/10; replay false alarm on a fixed-port server, LF.2197 in progress). Since LF.2185: web-todo 3, expenses-api 3; hours-cli 3 not delivered (LF.2186; hours-cli 4 delivered).
- **Qualification batch 1 (done 12-18 07:25 JST, frozen 78e00d5a; result `reports/batches/2026-12-18-qualification-batch-1-result.md`):** 50 starts, all scored. Q1 94% pass, Q2 94% pass, Q3 4 silent losses (8%) pass at the limit, Q4 2 disputed holds pass at the limit, **Q5 18 of 25 briefs (72%) fails by one**, Q6 11 of 14 pass at the limit, Q7 pass, Q8 p90 117 min pass, **Q9 not met as built** (notes uncapped). Stop rule: one fix bundle (at most five items) and one repeat on new first-contact briefs; go/no-go is the owner's on 12-20. The owner's hosted medium run run-cbe97dcc failed 13:37 12-17 ($67.40 of $95); owner decision: resume it on Sonnet after the bundle is deployed.
- Release gate (owner 12-13: evidence first): default-allow built 12-16 (LF.2203, LF.2263, LF.2264), not deployed (`reports/audits/2026-12-13-gate-replay-evidence.md`).
- New offline tools: `loop.sh scorecard`, `loop.sh gate-replay`, `scripts/loop/pack_conformance.py`, a ratchet on stack tokens outside `stacks/`. Root causes: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`.
- Last deployed 1445f00a (12-19 06:49 JST, into notes-api-hono and notes-api-falcon, both now mixed; both suites green): LF.2281 (a setup's smoke test asks for none of the brief's behaviour; seen on hono), LF.2282 (on a runner layer the start script the setup stage wrote is the builders' to change; seen on falcon).
- Deployed before that, 0671d9d8 (12-19 00:52 JST, into the live runs; both suites green on 750f12ac, 19229 passed): LF.2276 (a command waits for the writes sent before it), LF.2277 (a kept setup holds placeholders, no product code; old entries are not replayed), LF.2278 (a Python package is a folder inside the project), LF.2279 (a standard library's module names are not frameworks), LF.2280 (a pinned test name is a valid identifier).
- Last deployed 456c2b51 (12-19 08:22 JST, no run running; both suites green, 19254 passed): LF.2283 (a behaviour inside a list headed "no" is not read as added), LF.2285 (a finding calling present files missing holds no release), LF.2286 (a suite needs 12 GB free). LF.2284 is the scorer's.
- Hosted medium run run-cbe97dcc: stopped by provider credit 08:52 JST, pin on Sonnet kept, resume after funds (owner). Model now served at :2001 (engine 'citron', 8 slots, 2 replicas; stable or no cache key hit 4 of 4, a fresh key per request 0 of 4); the four-run testing runs on it (26672a3a, 12-18: textkit-lib delivered 8/8, 7/7, cache 62%; web-todo delivered 10/10, 6/6; polls-api 8/9 not_deliverable, an honest hold (an empty vote option answered 409, one hidden test lost, no silent loss)
- :2001 batch on 26672a3a, 20 scored (12-18 13:09 to 12-19 00:54): 19 delivered (with cuts or known defects included), 1 honest hold (polls-api 8/9), 2 silent losses: wordstats-cli 7/8 (`don't` counted as two words; filed) and openhours-lib 0/10 (package in the project root; `reports/audits/2026-12-18-flat-package-layout-openhours-lib.md`, fixed by LF.2277/2278).
- On 0671d9d8: league-api delivered 9/9, 6/6 (mixed). notes-api-ruby delivered_with_cuts 9/9, 8/8 (mixed). roombook-api delivered 10/10, 5/5 (mixed). openhours-lib on the same brief as the 0/10 loss: 10/10, 5/5, clean (LF.2277/2278 verified on one run). accesslog-cli 9/9, 4/4 (known defects) and dupes-cli 10/10, 5/5 delivered, both clean on 0671d9d8. tipsplit-page 9/9, 5/5 delivered (known defects). web-todo-react 10/10, 6/6 delivered (known defects). countdown-page 9/10, 4/5: scored a SILENT LOSS but DISPUTED (the product marks "every year" on each entry after adding, as its locked test does; the held-out rig only looks for that control in the add form). notes-api-java 9/9, 8/8 delivered.
- Since 05:06: guestbook-app 9/9, 4/4 delivered (known defects). notes-api-rust 9/9, 8/8 (known defects), notes-api-csharp 9/9, 8/8 delivered, notes-api-falcon 9/9, 8/8 with cuts (mixed). Live: notes-api-hono (mixed), notes-api-stale-knowledge (06:49), fullstack-reading-list (06:50), tasks-api-change (07:11). Host memory: the model engine process holds ~62-71 of 91 GB; refill only at about 12 GB available.
- 12-19 07:59 JST the model server on :2001 was killed (out of memory, a test suite started here with 7 GB free). Started again 08:48 with the owner's command, which may be used after any crash (`owner-decisions.md`); the four paused runs resumed 08:50 (mixed): notes-api-hono, notes-api-stale-knowledge, fullstack-reading-list, tasks-api-change. The server's prompt cache grows until about 4 GB is free.
- Owner 12-19 09:30 JST: six runs at once from now on (refill at once). 09:39 JST deployed 0aedd58c (LF.2287-2289; both suites green, 19269 passed) with no run live, `MAX_CONCURRENT_RUNS=6`; 09:41 started six, clean: fullstack-bookmarks, fullstack-bookmarks-py, polls-api, wordstats-cli, hours-cli, notes-api-hono (checks LF.2289). Scored before it (mixed): reading-list 10/10 delivered, stale-knowledge 9/9 delivered, tasks-api-change 15/15 with known defects.
- 12-19 09:25 JST: notes-api-hono **failed** at 18/18 acceptance, 9/9 hidden: an unfixable finding about the acceptance suite's runner held the sprint (`reports/product-reviews/2026-12-19-notes-api-hono.md`). Fixed by LF.2288-2289, deployed with the restart to six runs.
- 12-19 10:52 JST: wordstats-cli (clean, 0aedd58c) scored 8/8, 6/6, delivered, 70 min with six runs sharing the server (`reports/product-reviews/2026-12-19-wordstats-cli.md`); its slot refilled with web-todo (run-a43e9025).
- 12-19 11:19 JST: polls-api (clean) **silent loss** 8/9: the specification wrapped a list in a key the brief never named (`reports/product-reviews/2026-12-19-polls-api.md`). Fixed by LF.2290, not yet deployed (no live run needs it past architecture). polls-api left the held-out set; a new held-out brief is owed. Refilled with textkit-lib (run-c29bca7d).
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
