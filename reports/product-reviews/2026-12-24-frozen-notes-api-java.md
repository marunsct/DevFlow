# notes-api-java (ARM 52), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); b8430861, then c25e5891 from 02:18 JST
(`mixed_versions`). LF.2338 on. Ran at ten runs at once (01:48-06:04 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-java, run-4a1cf1a9 | A, E | 9/9 | 8/8 | 9/9 | 1.0 (1.0) | 256 min |

## What worked

- Full marks everywhere, and handoff 1.0.
- Arm A made the largest gain of the night. Over three rounds before the last lock it kept 5 tests and refused 1 that
  changed the product. On 10 changes tried, the suite went from catching 0.3 to 0.9. The final mutation score is 1.0.

## What did not

- At least seven review notes were open at the lock, all naming tests the suite lacks: an empty list, an absent `body`, `id`
  as a number, the `Location` header, malformed JSON, and two more on headers and methods. The suite still caught
  every planted bug.
- LF.2338 rewrote one unit test file, and the rewrite was put back.
- 256 minutes, with 14 refused tool calls, among them role permissions and command time limits.

## Added value

A correct Java service with a full-strength suite. Arm A's lift from 0.3 to 0.9 is the largest single lift for it
tonight.
