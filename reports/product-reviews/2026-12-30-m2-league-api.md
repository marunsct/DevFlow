# league-api (Measure run 2, queue line 1), 2026-12-30

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338
(`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`) on, `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` off. Ran 13:10 to
15:29 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Handoff | Verdict | Active (paced / waited) |
|---|---|---|---|---|---|---|
| league-api, run-f5d3b1f5 | 9/9 | 6/6 | 8/8 | 1.0 | not deliverable (honest: under-claims) | 139 min (110 / 28) |

## What happened

- Every hidden, quality and capability test passes, yet the run calls itself not deliverable. The locked suite ended
  30 passed and 1 failed: AC-4 and AC-5 (data written before a restart is still there after it) never passed in the
  harness's own measurement, through six test rounds and one re-plan, and shipped deferred. The hidden tests of
  persistence pass, so the product keeps its data; the locked restart test, or the harness's way of running it, does not
  show it. The verdict is honest in the safe direction: it never claims more than it proved.
- Fixing was heavy: 8 defects raised, 2 closed, 6 test rounds, a rewrite of `src/app.js` after the fixer gave up on
  smaller fixes. Tool failure rate 5.5%. 11.1M input tokens, 74% from cache, 232 model calls.
- Three locked tests (list orders and the table's sort) were reclassified under dispute.
- 28 of 139 minutes were waits for the shared model.

## Gaps the release named

- AC-4 and AC-5 deferred (above). Three code-review findings after the escalation were fixed once and not reviewed
  again (DR-16), one about an oversized request body answered as a server error.
- The contract line `AC-5 command sh start.sh` was not checked at release: "'sh' is not permitted for role
  'testing_specialist'". Filed as M2.1 in `docs/improvement-plan.md` (22 such refusals on the last four versions).
- One mutation survived (`src/app.js` line 14, `||` to `&&`); one write line was not sent 16 creates at once.

## Features to improve

- When the locked restart test fails while the product's data does survive, the harness should be able to tell "the
  product loses data" from "the test's restart does not work" before spending rounds on the product. A probe of its own
  (write, restart through the start line, read back) would settle which it is. Worth a look in the Fix batch with the
  persistence deferrals of earlier runs.
- M2.1: check a start-the-service contract line with the start probe, not as a one-shot command.
