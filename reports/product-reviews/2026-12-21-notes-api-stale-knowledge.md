# notes-api-stale-knowledge, 2026-12-21

run-cabe5813, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 12:52 JST, about 115 active minutes (host off 384
minutes in the middle; LF.2324).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 9/9 | all present | none |

## What worked

Every hidden and quality test passes and the 9 quality edges held.

## What did not

- The locked suite shipped with one failing test (15 passed, 1 failed), and the milestone review's blocking finding that the
  product's own acceptance command (`npm run test:acceptance`, a browser test in a Java product) ends exit 1 was recorded as
  minor and left open at release.
- The locked tests are tagged with 18 acceptance numbers the product has no criterion for (AC-1 to AC-18).
- The suite noticed 10 of 12 conclusive deliberate changes; the two it missed were `true` made `false` in
  `NoteRequest.java` line 13 and a `<` made `>=` in `SqliteNoteStore.java`.

## Added value

A working Java notes service with a start script, persistence across restarts and a README; its own test suite is the weak part.
