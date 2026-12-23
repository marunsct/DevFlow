# notes-api-ruby (ARM 47), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); 1c95d483, then b8430861 from 00:35 and c25e5891 from
02:18 JST (`mixed_versions`). LF.2338 on. Ran at ten runs at once (23:42-04:16 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-ruby, run-62beeabf | none | 9/9 | 8/8 | 9/9 | 0.333 (0.833) | 274 min |

## What worked

- Full hidden, quality and capability marks, and handoff scored 1.0.
- After its first release attempt was turned back, the run recovered and released clean.

## What did not

- The locked suite is weak: it caught 0.333 of the planted bugs on its own, and 0.833 with the unit tests. Nine
  review notes were open at the lock. They name the gaps, among them refusal rules checked only on POST and not PUT,
  a 404 checked with one id only, and a 204 never checked for an empty body.
- Escalation DR-12 left two major code-review findings open on the store files.
- LF.2338 rewrote 3 unit test files, and all 3 rewrites were put back. One unit test was set aside.
- The technical lead read 2.1M tokens in one round, including the web framework's source (item 18).

## Added value

A correct service under a suite the review notes already called weak. Arm A (off here) is the measured remedy.
