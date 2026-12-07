# Test suite slimming, 12-07

Owner asked (12-07) for the suite to be judged by the unit-testing skill and combined, deleted or changed as needed.
Ten reviewers (one per shard of about 200 files) worked in separate worktrees; their branches were merged and both suites run.

| | Before | After |
|---|---|---|
| Test files | 2,077 | 1,964 |
| Lines | 242,932 | 222,318 (-8.5%) |
| Tests collected | 24,960 | 17,939 |
| Suite / production-defaults suite | green | green (17,889 passed, 50 skipped) |

Most of the drop in collected tests is shard 07: four guards that ran once per file or pair now run once each and list every
offender (no run ids, no hidden duplicate definitions, deprecated imports, the role x language matrix). The line cut is far
below the one-third aim: most tests record a measured failure, prompt rules or pack data, which the skill says to keep.

## Per shard (lines before -> after)
00: 19,813 -> 19,425 | 01: 20,983 -> 19,849 | 02: 20,197 -> 17,933 | 03: 21,262 -> 20,895 | 04: 20,427 -> 18,460 |
05: 22,061 -> 19,654 | 06: 23,181 -> 21,259 | 07: 35,459 -> 31,132 | 08: 29,977 -> 26,139 | 09: 28,320 -> 26,320

## Deletions the reviewers flagged as the only guard of something (owner to double-check)
- Wiring: `loop.sh` text checks (suite runs `npx tsc -b`, `suite-production` sets `HARNESS_TEST_PRODUCTION_DEFAULTS`,
  builds tagged by commit and rollback, backup retention 7 daily / 4 weekly, `loop.sh patterns` and `measuring`,
  `effects gate`, `loop.sh ready` ADVISORY line, `RUN_NAME` wiring); the audit lines for salvaged replies, pauses and
  prefill:decode; `reached_from_here` in the readiness script; `ship_live` growing the pool.
- Nothing now proves at node level that a Go-only sprint runs the security review (shard 06).
- The run page's wiring to `readRunDefaults`/`saveRunDefaults` and the owner's rating on the delivered run page (UI text).
- A run's switch settings read once rather than on every check (shard 04, possible Postgres load guard).
- The gate holds no language-specific code (owner rule 2026-10-20, source-text check removed, shard 08).
- Every node reading a state key is guarded (`test_missing_upstream`, only seven named nodes still run).
- Role-agent middleware wiring, `exports_tools` wiring, `recover-orphans` grace, `NEAR_GREEN_REPLANNED_ONCE` registration.
- `support_matrix` values, `SANDBOX_MOST_PROCESSES` 4096, the read-ladder values 2/3/6/12, model request timeout window
  (three tests), `fullstack-vue-express` entrypoints, `RunQueueFull` -> 409.
- Crash guard `test_the_check_never_raises` (held declarations), no replacement.
Each reviewer's full list is in its commit message and report; restore any of them on request.

## Notes
- Pytest imports `app` from the main checkout's `src/`; mutation checks in some shards used a `PYTHONPATH` copy, others
  were reasoned, not run.
- A weak test left in place: `test_the_dead_letter_queue_is_bounded` asserts 5 <= 1000.
- Two flaky tests under load (shared-store lookups; a toolchain-misfit install) pass alone; not caused by the slimming.
