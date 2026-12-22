# notes-api-falcon, 2026-12-23 (third run)

run-1a710259, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Started 2026-12-22 22:19 JST, finished
2026-12-23 01:55 JST, wall 216 minutes, on the deployed 3f2d3336 throughout. The last run before the U2 switch-over.

| Hidden tests | Quality tests | Capability tests (new) | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | 9/9 | all present | none |

## What worked

The run passed every hidden, quality and capability test. Release was held back once when the stranger replay found a
README gap, and released after the README and the product were made to agree. Release pinned the dependencies to the
versions the tests ran with.

## What did not

- **The run was slow: 216 minutes, close to its 240-minute budget.** It went through five test rounds. The milestone
  review sent it back once for an adopted advice item that was not built, which meant a second build and a third
  defect round. 4.6% of tool calls failed.
- One locked test (a missing or empty title refused) was reclassified under dispute.
- One unit test on `start.sh` with `DATA_DIR` unset was set aside beside a green locked suite, so the verdict was
  "delivered with cuts". LF.2338 did not repair it.
- No mutation score: the scoring was cut by its time limit before the mutation step.

## Added value

A correct Falcon notes service. Its time went on review send-backs and test rounds rather than on missing behaviour.
