# State of the loop
The one file every session reads first (plan MF.6): what is live, what is running, the last runs, the next action.
At most 150 lines and 16,000 characters, rewritten, never appended. Updated in every commit that changes any of those;
the block below is written by `loop.sh state`. The map of all documents is `docs/README.md`; open work is
`docs/improvement-plan.md`; how the product works is `docs/PRODUCT.md`; how to run and test it is `docs/HANDOVER.md`;
decisions in force are `docs/owner-decisions.md`; old information is found through `docs/ARCHIVE.md`.
<!-- state:generated -->
**As of:** 12-17 15:36 JST (written by `loop.sh state`). Harness 03497f51 committed; 78e00d5a deployed (not the same).
**Live, and stopped in the last day:** run-274ea806 paused at principal_architect; run-42b0d9d7 paused at specialist_dispatch; run-cbe97dcc failed at awaiting_approval:defect_fix_1_0; run-16c179eb failed at awaiting_approval:defect_fix_2_0; run-5290f563 failed at failed
**Last scored:** run-8ff1b901 expenses-api 10/10 (completed, 61 active min, handoff 1.0; scored 12-17 15:07 JST); run-e4377cf5 textkit-lib 7/8 (completed, FALSE ACCEPTANCE, 50 active min, handoff 1.0; scored 12-17 14:52 JST); run-eacc7b5e wordstats-cli 8/8 (completed, 34 active min, handoff 1.0; scored 12-17 13:53 JST).
<!-- /state:generated -->

## Live now
<!-- live:generated -->
| | |
|---|---|
| Phase | Release candidate `rc-rc9` at 967cdd06, cut 2026-12-05 12:56 JST (fixes to LF.2086). |
| Models | Last scored run on `Qwen4 35B A3B GSQ-RCO` at `host.docker.internal:4001`; the server named itself `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf`. |
| Harness | 03497f51 committed; 78e00d5a deployed (not the same); the fix log's latest row LF.2270. |
| Runs | 5 live: run-274ea806 paused at principal_architect; run-42b0d9d7 paused at specialist_dispatch; run-cbe97dcc failed at awaiting_approval:defect_fix_1_0; run-16c179eb failed at awaiting_approval:defect_fix_2_0; run-5290f563 failed at failed. |
| Switches | 56 fixes built in (always on); 96 optional switches in 23 groups, 52 on by default (`docs/measuring.md`, `loop.sh measuring`); none past its review day. |
| Operations | At most 2 runs at once (the worker's `MAX_CONCURRENT_RUNS`). |
| Suites | `suite` green on b1323bf0 (clean tree, 2026-12-16 23:16 JST); `suite-production` green on b1323bf0 (clean tree, 2026-12-16 23:18 JST). |
<!-- /live:generated -->

Kept by hand (the table above is written by `loop.sh state`):
- Phase: LAUNCH PLAN accepted 12-02 (first users 12-10 / 12-15; 12-15 not reachable on the current criteria, owner to decide).
- Count, restarted on 15fb1e8 (FRONTIER=false): 24 of 24 clean runs counted: notes-api 3, csvsum-cli 3, wordstats-cli 3 (one with cuts), shortlinks-api 3, textkit-lib 3, tasks-api 3 (one with cuts), notes-api-js 3, bookmarks-py 3 (one with cuts). Held-out so far (strict gate unreachable): delivered 17 of 23 runs: reading-list 1 and 2, hours-cli 1, 2, 4 and 5, reading-list 3 (with known defects), expenses-api 2 and 4, pantry-api 2, 3 and 4, web-todo 3, notes-api-hono 1, 2 and 3; not delivered: expenses-api 1 and pantry-api 1 (false alarms, fixed), web-todo 1 (red unit test), web-todo 2 (over budget; LF.2185 too late), web-todo 4 (false alarm, LF.2189), web-todo 5 (10/10 but README `npm start` with no start script; LF.2194), web-todo 6 (10/10; replay false alarm on a fixed-port server, LF.2197 in progress). Since LF.2185: web-todo 3, expenses-api 3; hours-cli 3 not delivered (LF.2186; hours-cli 4 delivered).
- **Qualification batch 1 (12-17, frozen 78e00d5a, rules in `reports/batches/2026-12-17-qualification-batch-1.md`):** 18 of 50 starts; 13 of 14 scored at full hidden marks, 1 failed start (model-server fault), 1 silent loss (textkit-lib title_case whitespace). **Owner paused all runs 12-17 15:13 JST** (rows 17 web-todo, 18 notes-api-js paused; start nothing, resume only on the owner's word). The owner's hosted medium run run-cbe97dcc failed 13:37 ($67.40 of $95 spent); owner decision: resume it after the batch.
- Release gate (owner 12-13: evidence first): default-allow built 12-16 (LF.2203, LF.2263, LF.2264), not deployed (`reports/audits/2026-12-13-gate-replay-evidence.md`).
- New offline tools: `loop.sh scorecard`, `loop.sh gate-replay`, `scripts/loop/pack_conformance.py`, a ratchet on stack tokens outside `stacks/`. Root causes: `reports/reviews/2026-12-12-fable-two-months-root-cause-review.md`.
- Last deployed 78e00d5a (12-16 23:41 JST: LF.2203, LF.2261-2264). Held for after the batch: branches `fix-forced-tool-choice-wording` (056845ba) and `prompt-cache-fix` (079571bd), plus the C2-C4 tools; then both suites, deploy at a gap, resume run-cbe97dcc.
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
