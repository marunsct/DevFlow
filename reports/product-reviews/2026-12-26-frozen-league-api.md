# league-api (ARM 103), 2026-12-26

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 01:35 to 03:53
12-26 JST.

| Run | Arms on | Hidden | Quality | Capability | Handoff | Harness result | Wall |
|---|---|---|---|---|---|---|---|
| league-api, run-8eabd06d | A, C, E | 9/9 | 6/6 | 8/8 | 1.0 | failed, locked suite 13 passed / 2 failed | 138 min |

## What happened

- The product is right by every hidden set, but the run failed. Its one sprint used its 3 of 3 remediation attempts,
  and the rule against re-planning a near-green sprint a second time ended the run. It did not ship with its defects named.
- The loop ran about six rounds of fixing and re-fixing, then a second test round, then escalation. Defects left open
  were 12, against a 5-run mean of 4. One fix was reverted.
- What still failed at the end: a unit test of how the table orders teams level on points and goal difference, and a
  store that reads `DATA_DIR` once when the module loads, so a test that sets its own folder never reaches it. The
  harness's own diagnosis named the second one correctly. One round reported 5 failures that then passed on the
  harness's own rerun.

## Filed

- Plan §3.00 item 41, together with CAP medium-2 whole (20/20 yet failed, 12-25): a run whose hidden tests all pass
  should not end as "failed" because a near-green sprint ran out. Read the failing locked tests first. It changes no
  hidden score, so it waits until after the frozen week.
