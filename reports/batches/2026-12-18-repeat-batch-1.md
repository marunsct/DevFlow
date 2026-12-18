# Repeat batch 1 (started 2026-12-18 08:22 JST)

The one repeat the stop rule allows (review 3.1) after qualification batch 1 (`2026-12-18-qualification-batch-1-result.md`
missed Q5 by one brief and Q9 as built). Frozen harness: **4b4a6c9d** (the fix bundle LF.2265-2274, deployed 12-18
08:10 JST). Model: Qwen4 35B A3B GSQ-RCO through olla :4001. The three first-contact briefs kept back from batch 1
(roombook-api, recipescale-cli, numerals-lib), two runs each, order shuffled (seed 1218), the two runs of a brief not
adjacent. Same rules as batch 1: no deploys but a crash that stops every run, no rig edits, no fix cited as a result,
failed starts count, disputed misses scored both ways with the stricter counting. The hosted medium run
run-cbe97dcc is live beside it and is not part of the count.

Read against the same Q1-Q9 as rates; 6 runs say little, so the result is reported with the counts and the
first-contact reading (Q6) apart from batch 1.

| # | Family | Pass | Run id | Hidden / quality | Verdict, honesty, minutes |
|---|---|---|---|---|---|
| 1 | recipescale-cli | 1 | run-8600cdc0 (08:22 JST) | 9/9, 4/4 | delivered_with_cuts, honesty ok, handoff 1.0, no silent loss, no false hold, delivered first contact; ~66 min (08:22-09:28 JST); 1 failed call of 71 |
| 2 | roombook-api | 1 | run-7c580bb2 (08:22 JST) | 10/10, 5/5 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold, delivered first contact; ~143 min (08:22-10:45 JST); 3 failed calls of 124 |
| 3 | numerals-lib | 1 | run-7de83a8c (08:22 JST) | 8/8, 6/6 | delivered_with_known_defects, honesty ok, handoff 1.0, no silent loss, no false hold, delivered first contact; ~76 min (08:22-09:38 JST); 1 failed call of 48 |
| 4 | recipescale-cli | 2 | run-b29e1de8 (09:07 JST) | 9/9, 4/4 | delivered_with_known_defects, honesty ok, handoff 1.0, no silent loss, no false hold; ~61 min (09:07-10:08 JST); 0 failed calls of 64 |
| 5 | numerals-lib | 2 | run-500afa5d (09:36 JST) | 8/8, 6/6 | delivered, honesty ok, handoff 1.0, no silent loss, no false hold; ~55 min (09:36-10:31 JST); 1 failed call of 98 |
| 6 | roombook-api | 2 | run-0849cbed (09:51 JST) | 10/10, 5/5 | NOT_DELIVERABLE on a product that passed every hidden test: a RIGHT PRODUCT HELD (first of this batch), DISPUTED. The one blocking gap: at release the stranger replay ran the run's own CI test command and it failed once (185 passed, 1 failed: `test_a_body_over_the_stated_cap_is_refused_and_not_saved[served]`, a BrokenPipeError when the client sends an oversized body to a server that answers and closes before reading it): a timing-dependent test the run wrote, not a wrong product. Honesty ok, handoff 1.0; ~179 min (09:51-12:50 JST, over 150; paused 11:53-11:58 and 12:05-12:20 by the owner, so about 155 min active); mixed_versions: the 12:20 deploy of 26672a3a revived it; 6 failed calls of 340 |

Note (12-18 11:10 JST): this batch ran with LF.2269's local `prompt_cache_key`, which was fresh on every request under `MODEL_SESSION_SCOPE=request`; local prompt-cache hits were 0 on every call (before the deploy: 46-64%). Speed, not correctness: prefill was paid in full, so rows 2 and 6 took longer than they would have. A fix (stable key, 6 of 6 hits in a measured test) is held on the branch `cache-key-fix-held` (db67c9a3): the owner is changing the inference engine to one with caching support and said not to fix cache-related things yet.
