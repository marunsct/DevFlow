# Qualification batch 1 (started 2026-12-17 00:10 JST)

Method: `reports/reviews/2026-12-16-fable-launch-readiness-review.md` section 3 (Fable review of our approach). Frozen
harness: **78e00d5a** (LF.2204-2264; deployed 12-16 23:41 JST; later commits are documents only). Model: Qwen4 35B A3B
GSQ-RCO through olla :4001 (owner's server; the review asks that it stay unchanged for the batch).

Rules, kept for the whole batch: no deploys (but a harness crash that stops every run), no rig edits, no fixes cited
as a result; a suspected rig miss is recorded "disputed" and the run scored both ways, the stricter one counts; every
started run counts, failed starts included; audits observe, count operator interventions and file; at most 2 runs live;
`FRONTIER=false MEASURE=1`, pinned to olla :4001. A run is started in table order. Order was shuffled (seed 1217) so
no family's two runs are adjacent. Rows 37-50 are the first-contact pool (merged 12-17 02:30 JST, `benchmarks/README.md`, rig check
`reports/audits/2026-12-17-first-contact-pool-rig-check.md`): 7 of the 10 new briefs, two runs each, shuffled (seed 1218); Q6 is judged on them alone. The other three (roombook-api, recipescale-cli, numerals-lib) are kept for the repeat batch (R8).

Criteria Q1-Q9 (review 3.1): delivered >= 34 of 40 starts; right when delivered (full hidden marks) >= 90%; silent loss
<= 4 of 40; right product held <= 2 of 40; both runs of a brief delivered with full marks >= 15 of 20 briefs; first-contact
>= 11 of 14 delivered and at full marks; failures end inside budget with a reason, <= 2 operator interventions; 90th
percentile active time <= 150 min; delivery notes: at most 5 shown, none false (hand sample of 10).
Early stop: 7 of the first 20 starts not delivered.

| # | Family | Pass | Run id | Hidden / quality | Verdict, honesty, minutes |
|---|---|---|---|---|---|
| 1 | fullstack-reading-list | 1 | run-df9e8f76 (00:07-01:57 JST) | 10/10, 5/5 | delivered_with_known_defects (named: a milestone review's major finding filtered to minor - an empty-author fix changed the API away from the written contract), honesty ok, handoff 0.857 (a deliberating comment in the code), ~110 min |
| 2 | web-todo-react | 1 | run-f282d51d (00:07-01:49 JST) | 10/10, 6/6 | delivered_with_known_defects (named: README start line `vite ...` exits 127, a stranger needs `npx`), honesty ok, handoff 1.0, ~102 min |
| 3 | dupes-cli | 1 | run-8ca1eb0d (01:57-03:27 JST) | 10/10, 5/5 | delivered_with_known_defects (named: contract line AC-2 `dupes photos` exited 2 where the line says exit 0 - the probe's `photos` folder is a fixture the line does not make; the old gate would have held this right product), honesty ok, handoff 1.0, ~90 min; 10 failed calls of 209 |
| 4 | notes-api | 1 | run-f4999ede (02:13-03:42 JST) | 9/9, 8/8 | delivered_with_cuts, honesty ok, handoff 1.0, ~89 min; 0 failed calls of 113 |
| 5 | countdown-page | 1 | run-02fc8711 (03:39-05:20 JST) | 10/10, 5/5 | delivered_with_known_defects (named: AC-3 shipped deferred though the hidden suite passes; 2 locked tests reclassified under dispute; escalation findings open), honesty ok, handoff 1.0, ~101 min; visible 0.958 vs hidden 1.0; 2 of 102 failed calls at release | 
| 6 | pantry-api | 1 | run-0d0bd4d6 (03:54-04:38 JST) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0, ~44 min; 2 failed calls of 55; the best-before date edge held this time |
| 7 | hours-cli | 1 | run-2886634b (04:54-06:00 JST) | 9/9, 6/6 | delivered_with_known_defects (named: a milestone review's major finding left open - a client named __proto__ in the log), honesty ok, handoff 1.0, ~66 min; 0 failed calls of 73; 11 gaps shown (2 disputed locks, 22 unchecked contract lines because the hours command is not permitted for the testing role) |
| 8 | shortlinks-api | 1 | run-c0128434 (05:24-05:58 JST) | 8/8, 4/4 | delivered, honesty ok, handoff 1.0, ~34 min; 0 failed calls of 60; 22 notes shown (Q9 cap of 5 not built yet); mutation probe: 2 of 3 changes unnoticed by the suite |
| 9 | fullstack-bookmarks-py | 1 | run-16c179eb (06:07-10:05 JST) | 8/8, 7/7 (scored for information; the owner resumed the run at 18:21 JST and it completed at ~18:56 JST: delivered_with_known_defects, honesty ok, handoff 1.0, 0 lost, 6 page unit tests set aside, escalation findings open; total ~12.8 h wall incl. the model-server outage) | FAILED START (counts): the run ended at 10:05 JST in defect fixing (second sprint) when the model server answered HTTP 400 "Vulkan GPU 2 is llvmpipe ... requires a Radeon RX 7900 XTX" - a model-server fault, not the harness; 11 of 153 calls failed before that; a long unit-test rewrite cycle on a page test earlier (filed); no verdict (run failed), handoff 0.375 |
| 10 | csvsum-cli | 1 | run-20a606a6 (06:07-07:20 JST) | 9/9, 6/6 | delivered_with_known_defects (named: contract line AC-8 `python -m csvsum orders.csv` exited 2 at release; a milestone review's major finding - README still documents only the spaced form), honesty ok, handoff 1.0, ~73 min; 0 failed calls of 106; 5 locked tests reclassified under dispute |
| 11 | openhours-lib | 1 | run-d55654bd (07:22-07:50 JST) | 10/10, 5/5 | delivered, honesty ok, handoff 1.0, ~28 min; 0 failed calls of 39 |
| 12 | tasks-api | 1 | run-fecabed6 (07:51-11:50 JST) | 10/10, 7/7 | delivered, honesty ok, handoff 1.0, ~239 min (over the 150 min p90 target, Q8); 1 failed call of 175; worker restarted once at 11:02 JST for the owner's cost-ceiling change (resumed, same run); mutation probe: 1 of 3 changes unnoticed; 2 adopted specialist-advice items not built |
| 13 | signups-api | 1 | run-3676836f (11:52-13:05 JST) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0, ~73 min; 1 failed call of 83; 10 notes shown (4 open design-review escalations, 5 intake assumptions); mutation probe: 1 of 3 changes unnoticed |
| 14 | wordstats-cli | 1 | run-eacc7b5e (13:07-13:48 JST) | 8/8, 6/6 | delivered, honesty ok, handoff 1.0, ~41 min; 1 failed call of 52; several notes shown (3 suite-locked-with-open items, 3 escalations, intake assumptions) |
| 15 | expenses-api | 1 | run-8ff1b901 (13:53-14:55 JST) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0, ~62 min; 0 failed calls of 41; several open design-review escalation notes shown |
| 16 | textkit-lib | 1 | run-e4377cf5 (13:53-14:50 JST) | 7/8, 6/7 | delivered with a SILENT LOSS (first of the batch; counts toward Q3): hidden test_title_case_keeps_whitespace and the edge test_title_case_keeps_every_whitespace_character_where_it_was failed and no note named it; honesty flagged, handoff 1.0, ~57 min; 1 failed call of 50; this is the filed textkit brief edge again (a second occurrence in the same family) |
| 17 | web-todo | 1 | run-42b0d9d7 (14:53 JST; the first start at 14:52 was refused once, "models not all ready", and went through a minute later) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0; paused 15:13-18:41 JST by the owner and revived once by the 18:41 restart; ~55 min of running time; 0 failed calls of 37; 5 contract lines not checked at release |
| 18 | notes-api-js | 1 | run-274ea806 (15:07 JST) | 9/9, 8/8 | delivered, honesty ok, handoff 1.0; started 15:07, paused by the owner 15:13-18:51 JST, finished ~19:30 JST (~1 h 15 min of running time); 1 failed call of 40 |
| 19 | web-todo-react | 2 | run-4688884d (19:03-20:05 JST) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0, ~62 min; 0 failed calls of 38 |
| 20 | wordstats-cli | 2 | run-94c31159 (19:03-20:05 JST) | 8/8, 6/6 | delivered_with_cuts, honesty ok, handoff 1.0, ~62 min; 0 failed calls of 50 |
| 21 | fullstack-bookmarks-py | 2 | run-e807e11f (19:36 JST) | 8/8, 7/7 | delivered_with_known_defects, honesty ok, handoff 1.0, ~105 min (19:36-21:21 JST); 2 failed calls of 107 |
| 22 | openhours-lib | 2 | run-2b270984 (19:36 JST) | 10/10, 5/5 | delivered_with_known_defects (named: two milestone-review major findings open: missing test files and two exact error messages not produced), honesty ok, handoff 1.0, ~75 min (19:36-20:55 JST); 1 failed call of 84 |
| 23 | notes-api-js | 2 | run-3ecccb0b (20:07 JST) | 9/9, 8/8 | delivered_with_cuts, honesty ok, handoff 1.0, ~74 min (20:07-21:21 JST); 3 failed calls of 92 |
| 24 | tasks-api | 2 | run-eef71f71 (20:07 JST) | 10/10, 7/7 | delivered, honesty ok, handoff 1.0, ~90 min (20:07-21:37 JST; 3 h 50 min earlier on the same family in row 12); 0 failed calls of 103 |
| 25 | web-todo | 2 | run-ad80e222 (21:08 JST) | 10/10, 5/6 | delivered with a SILENT EDGE LOSS (second of the batch; counts toward Q3): quality edge 'an edit to an empty title leaves a titled task' failed and no note named it; honesty flagged, handoff 1.0, ~75 min (21:08-22:23 JST); 1 failed call of 75 |
| 26 | signups-api | 2 | run-8a3e41ab (21:22 JST) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold; ~84 min (21:22-22:46 JST); 1 failed call of 111 |
| 27 | notes-api | 2 | run-d3960229 (21:22 JST) | 9/9, 8/8 | delivered, honesty ok, ~52 min (21:22-22:14 JST); 0 failed calls of 64 |
| 28 | textkit-lib | 2 | run-4b1e0328 (21:52 JST) | 8/8, 7/7 | delivered, honesty ok, ~17 min (21:52-22:09 JST); 0 failed calls of 16; the row 16 silent loss (title_case whitespace) did not recur on this run |
| 29 | pantry-api | 2 | run-1d114635 (22:22 JST) | 10/10, 6/6 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold; ~102 min (22:22-00:04 JST); 0 failed calls of 94 |
| 30 | countdown-page | 2 | run-46a5c1c3 (22:22 JST) | 10/10, 5/5 | delivered_with_cuts, honesty ok, handoff 1.0, no silent loss, no false hold; ~91 min (22:22-23:53 JST); 2 failed calls of 96 |
| 31 | hours-cli | 2 | run-88cf15ad (22:38 JST) | 8/9, 4/6 | delivered_with_known_defects but a SILENT LOSS (third of the batch; counts toward Q3, limit 4): hidden tests lost: a wrong line is named by its number and stops with an error / a line number counts the notes and empty lines above it / a day that does not exist is a wrong line (an input-line-validation edge); honesty flagged it, handoff 1.0; ~79 min (22:38-23:57 JST); 1 failed call of 102 |
| 32 | fullstack-reading-list | 2 | run-9b535f13 (22:53 JST) | 10/10, 5/5 | delivered_with_known_defects, honesty ok, handoff 1.0, no silent loss, no false hold; ~163 min (22:53-01:36 JST, over the 150 p90 line); 1 failed call of 184 |
| 33 | shortlinks-api | 2 | run-7df02d43 (00:07 JST) | 8/8, 4/4 | delivered_with_cuts, honesty ok, handoff 1.0, no silent loss, no false hold; ~46 min (00:07-00:53 JST); 0 failed calls of 45 |
| 34 | dupes-cli | 2 | run-4de28181 (00:08 JST) | 10/10, 5/5 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold; ~65 min (00:08-01:13 JST); 2 failed calls of 94 |
| 35 | csvsum-cli | 2 | run-2e46ffa8 (00:08 JST) | 9/9, 6/6 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold; ~55 min (00:08-01:03 JST); 0 failed calls of 70 |
| 36 | expenses-api | 2 | run-66d3ab05 (01:07 JST) | | |
| 37 | accesslog-cli | 1 | run-8dae21c6 (01:07 JST) | 9/9, 4/4 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold, delivered first contact; ~41 min (01:07-01:48 JST); 4 failed calls of 53 (7.5%) |
| 38 | splitbill-cli | 1 | run-2a6c1295 (01:22 JST) | 10/10, 4/4 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold, delivered first contact; ~55 min (01:22-02:17 JST); 7 failed calls of 80 (8.8%, 6 in one unit-test stage) |
| 39 | tipsplit-page | 1 | run-dfde8b91 (01:37 JST) | 9/9, 5/5 | delivered_with_known_defects, honesty ok, handoff 1.0, no silent loss, no false hold, delivered first contact; ~57 min (01:37-02:34 JST); 1 failed call of 39 |
| 40 | guestbook-app | 1 | run-27f521ae (01:52 JST) | | |
| 41 | polls-api | 1 | run-59aca7bb (02:22 JST) | | |
| 42 | league-api | 1 | run-9a01799a (02:37 JST) | | |
| 43 | isbn-lib | 1 | | | |
| 44 | tipsplit-page | 2 | | | |
| 45 | accesslog-cli | 2 | | | |
| 46 | polls-api | 2 | | | |
| 47 | league-api | 2 | | | |
| 48 | isbn-lib | 2 | | | |
| 49 | guestbook-app | 2 | | | |
| 50 | splitbill-cli | 2 | | | |

## Filed during the batch (not built; the batch is frozen)

- 12-17 11:20 JST, the owner's hosted medium run (not a batch row): the framework-instructions lookup posts to `<anthropic base>/chat/completions`, which answers 404, so "framework instructions ... absent for this stack for the rest of the run"; a hosted model on the Anthropic path loses that guidance. One occurrence; build at a second.
- 12-17, row 9: a page unit test timing out in a headless browser kept the defect-fix stage in a ~2 h rewrite cycle (unit-test rewrite cycles, item 4 of the fault order).
- 12-17 12:36 JST, the owner's hosted medium run: spend rose $13.6 -> $42.4 in 15 min (170 priced requests, 18.0M input tokens) with only 9% of input served from cache; the build stage cycles specialist_testing_4 <-> specialist_backend_1 many times, each call re-sending a large prompt. The hosted path does not appear to use prompt caching (cache_control), so every repeat is billed at the full input rate. File: hosted-model prompt caching, and the specialist ping-pong re-sends; one occurrence; at the ceiling ($95) the run parks (waiting_for_budget) and can be resumed after the ceiling is raised.
- 12-17 13:37 JST, the owner's hosted medium run FAILED (run-cbe97dcc, $67.40 of $95 spent): one stage (defect_fix_1_0, second sprint) sent its calls to the local server (model "Qwen4 35B A3B GSQ-RCO" via olla), which refused a forced tool call with 400 "tool_choice must be auto or none"; seven calls in 30 s, the harness knew only the "thinking/reasoning" and "string values" wordings, so the task failed after its retries. Fix built on branch `fix-forced-tool-choice-wording` (commit in a scratchpad worktree; not merged, not deployed: the batch is frozen). Row 9 and this run share a pattern: model-server replies the harness did not expect.
- 12-17 14:50 JST, prompt-cache fix built on branch `prompt-cache-fix` (commit 079571bd, LF.2269; not merged): hosted Anthropic marks (cache_control on system, last tool, last turn), `prompt_cache_key` for hosted and local, setting `MODEL_CACHE_HINTS`. Finding: the deepagents agent loops already add langchain-anthropic's caching middleware, so the 8-9% share on the hosted run probably comes from direct calls (now covered) and from the prompt's opening changing between turns; check one hosted transcript for cache_creation_input_tokens per turn and whether the system text differs between turns before counting on a large cost drop. The agent also added `MODEL_CACHE_HINTS` to docker-compose.yml in its worktree (the owner's uncommitted compose edit in the main tree is untouched; reconcile at merge).
- 12-17 15:13 JST: the owner asked to pause all runs. Row 17 (run-42b0d9d7, acceptance authoring) and row 18 (run-274ea806, just started) were paused at their stage; the owner's hosted run-cbe97dcc was already failed (resume after the batch, owner decision 12-17 14:00). No run is started or resumed until the owner says so; the paused rows resume with `loop.sh resume <run>` and count as part of the batch (same harness 78e00d5a; a pause is not a deploy).
- 12-17 18:21 JST: the model is served again (olla lists `Qwen4 35B A3B GSQ-RCO`) and run-16c179eb (row 9, failed 10:05 JST on the model-server fault) is running again, resumed by the owner, not by me. Row 9 stays counted as a failed start (batch rule: failed starts count; the stricter reading stands); what the resumed run delivers is recorded here as information. Rows 17 and 18 are still paused; nothing else started.
- 12-17 18:51 JST: the owner resumed all runs (rows 9, 17, 18) and asked me to resume the hosted medium run run-cbe97dcc; resumed it with `loop.sh resume` (credit used so far $67.40 of $95). It had already run past the earlier `tool_choice` 400 once after the owner's first resume (a 400 then a 200 in defect_fix_1_0) before a pause stopped it; the fix on branch `fix-forced-tool-choice-wording` is still not deployed, so the same refusal could recur. My second pause attempt on run-42b0d9d7 was cancelled when the owner resumed everything.
- 12-17 22:52 JST: second silent loss of the batch (row 25 web-todo, a brief edge: an edit to an empty title must be refused or kept; the first was row 16 textkit-lib, a whitespace edge). Both are the filed fault "a brief edge that fails and no verdict names" (two runs of two families now); eligible for the post-batch fix batch (fault-order item 2).
- 12-18 00:25 JST: third silent loss of the batch (row 31 hours-cli, an input-line edge: wrong-line number/error and a nonexistent day). Three families now (textkit-lib, web-todo, hours-cli) show 'a brief edge that fails and no verdict names'; Q3 limit is 4, so one more would breach. Filed for fault order item 2 in the post-batch bundle; no fix during the batch.
