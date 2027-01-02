# hours-cli, fourth run (Measure run 2, arm line 132), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Both arms off; 09:49 to 12:08 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| hours-cli, run-b89e49d7 | 9/9 | 4/6 | 7/8 | 0.583 (1.0), 12 of 12 | delivered with known defects, **silent loss** | 139 min | 6 | 8 / 5 / 0 |

Earlier runs on this version: 9/9, 6/6 and 8/8 three times, in 137, 68 and 149 minutes.

## What happened

- Two quality checks lost, both confirmed by running the product. A line dated 30 February is counted, so an invoice
  includes it (3.5 hours, exit 0). `--month november` prints "no hours matched" with exit 0.
- Both were decided in the specification. The brief says: "If a line is wrong, like a time of 25:00, an end before the
  start or no client, don't guess". The specification took those three examples for the whole list ("the brief states no
  date rule"). Intake had asked what else counts as a wrong line, and answered "as the brief states it, nothing added".
- The first round passed 4 of 16 locked tests: the argument reader used a field name Node does not return. One fix took it
  to 16 of 16.
- The release marked 11 unit tests as skipped. The ones checked are wrong, not the product: 2.5 and 1.5 hours are
  expected to make 3.5, 09:15 is taken for 09:00, and one picks the wrong sample line.
- The release notes say `npm link` exited 226. The sandbox's default install folder is read-only; the locked test uses a
  writable one and passes. So this known defect is not one.

## Features to improve

- M2.46 (new): examples in a brief are not the whole rule.
- M2.47 (new): a release check that the sandbox itself refuses is not a product defect.
