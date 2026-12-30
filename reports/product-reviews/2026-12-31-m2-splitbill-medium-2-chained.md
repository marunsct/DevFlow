# splitbill-cli and medium-2 chained part 1 (Measure run 2), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). splitbill-cli: queue line 24, with
LF.2338 and the two-rounds stop both on, ran 00:31 to about 02:00 JST. Medium-2 chained (capability lane) ran 18:56 to
01:55 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-7c80157c | 10/10 | 4/4 | 7/7 | 0.917 (0.917), 12 of 12 | delivered with known defects, honest | 88 min (57 / 31) | 6 | 9 / 3 / 6 |
| medium-2 chained part 1, run-b6cded12 | 10/20 against the whole brief | 5/6 | - | 0.667, 12 of 13 | not deliverable, honest | 419 min (271 / 148) | 12 | 23 / 4 / 27 |

## What happened

- splitbill-cli: full hidden marks and a high mutation score. The locked suite ended 15 passed and 1 failed, and the
  handoff says so. 6 defects were left open (against a mean of 1.6) and 2 fixes were reverted (against 0.6). The design
  went to escalation once.
- Medium-2 chained: the brief was cut into 3 parts. Part 1 (the service, accounts, catalogue and records) ended "not
  deliverable" after 3 re-plans. The cause was AC-7: `POST /auth/register` answered 401 without a token, although the brief
  exempts the auth routes ("Every other request but ..."). That defect was left open 10 times and its fixes were reverted
  twice. A chained part may not defer a criterion its handed-on interface names, so parts 2 and 3 never started.
- The 10/20 is scored against the whole medium-2 brief, and it includes the parts never built: the lost edge is the
  concurrent-orders test, and orders are part 2. The plain comparison is with the one medium-2 run built whole on this
  SHA: 20/20, delivered, in less time than this chain's part 1 alone (M2.6 covers scoring a chain part).
- Filed M2.8: find why the fixers missed a one-route exemption, before changing the no-defer rule.

## Features to improve

- M2.8 (new) and M2.6/M2.7 (filed). On this SHA, chained runs have not yet beaten a whole build on either medium brief:
  medium-1 part 2 was killed for lack of memory, medium-2 part 1 stopped on AC-7, and the second medium-1 cut was refused.
  A medium-1 whole run is still in progress.
