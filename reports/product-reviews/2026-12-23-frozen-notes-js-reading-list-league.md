# notes-api-js (ARM 30), fullstack-reading-list (ARM 21), league-api (ARM 28), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), LF.2338 on. All three ran on 57de4b64 and were live at
the LF.2368 deploy (1c95d483, 19:23 JST), so all three are `mixed_versions`; ten runs at once throughout.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-js, run-bc10c8f7 | none | 9/9 | 8/8 | 9/9 | 0.583 (1.0) | 132 min |
| fullstack-reading-list, run-d3c7b8fe | none | 10/10 | 5/5 | 8/8 | 0.5 (0.583) | 313 min |
| league-api, run-c560739b | A, C, D, E | 9/9 | 6/6 | 8/8 | 0.5 (0.75) | 166 min |

## What worked

- All three pass every hidden, quality and capability test with full handoff marks.
- notes-api-js: no identical calls, only two review notes open at the lock; its unit tests catch every code change.
- league-api: arm D sent back 3 unit test files at writing (2 fixed there); arm A offered 4 tests and kept 3.

## What did not

- **fullstack-reading-list took over five hours and shipped AC-1 deferred.** Four design-review contradictions were
  escalated and left open (DR-16: the finished count, the status region, the address the server binds, and a code
  review's major finding on the page's first load, fixed once and not reviewed again). The acceptance criterion for the
  first load could not be made to pass after fixes and a re-plan; the locked suite ended 16 passed, 1 failed, with 11
  defects left open. The technical lead spent about an hour reading before its re-plan. Item 12 again.
- **league-api: arm A's measure overstated the suite again.** It measured the locked suite from 0.7 to 1.0 over
  10 changes; the scorer's mutation score is 0.5 over 12. Item 8. Three locked tests were reclassified under dispute,
  the specification added a rate limit the brief never names (escalated, left open), and `start.sh` needed the
  packs' `HOST` default at release.
- notes-api-js: three design-review contradictions were escalated and left open; 4 interface-contract lines were not
  checked at release.

## Added value

Three correct products. The day's two recurring harness weak points show again: contradictions left open after
escalation (reading-list paid five hours for it), and arm A's own measure reading higher than the scorer's.
