# dupes-cli and notes-api-falcon, second runs (Measure run 2, arm lines 82 and 79), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| dupes-cli, run-14dd3930 | 10/10 | 5/5 | 10/10 | 0.833 (0.833), 12 of 12 | delivered, honest | 56 min | 1 | 0 / 0 / 0 |
| notes-api-falcon, run-dffa3c31 | 9/9 | 8/8 | 9/9 | 0.5 (0.75), 12 of 14 | delivered with known defects, honest | 104 min | 6 | 6 / 5 / 0 |

Arms: dupes-cli had the two-rounds stop on and LF.2338 off; notes-api-falcon had LF.2338 on and the two-rounds stop off.
Times: dupes-cli 15:31-16:27 JST, notes-api-falcon 14:51-16:35 JST.

## What happened

- **dupes-cli** passed at the first test round. It skips a file it cannot read, where the first run's product had a real
  bug in this area. Six "the specification says opposite things" notes stayed open; none cost a hidden test.
- **notes-api-falcon** ships a second, dead service, and the harness put it there (M2.24):
  - The starting files were replayed from a setup saved by an earlier bookings product. They included
    `notes_api/main.py`, described as "Meeting room bookings service", built on `http.server` and answering only
    `/health`. The brief asks for Falcon.
  - The facts given to every stage kept naming that file as what the product serves. The real product is `app.py`,
    `store.py` and `server.py`, which `start.sh` runs, and which the locked and hidden tests reached.
  - The reviews were right to object, and their findings are still open at release. They are not stale.
  - A second attempt was spent on removing the file. It replaced the contents instead, and also put `pipefail` back into
    `start.sh`, which the test sandbox's `sh` refuses. The suite fell from 17 to 0 and the harness restored the earlier
    version, dead service included.
  - At release the harness added a `HOST` default to `start.sh` because "the product reads `HOST`". Only the dead file
    reads it. The product's own test forbids that line, so the test failed and was set aside as skipped.

## Features to improve

- M2.24: check a replayed setup for another product's code, and name the served file from what `start.sh` runs.
- After adding a line at release, a unit test that newly fails is evidence against the line. Take the line out before
  setting the test aside.
