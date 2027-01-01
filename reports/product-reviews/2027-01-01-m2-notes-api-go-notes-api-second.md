# notes-api-go and notes-api, second runs (Measure run 2, arm lines 85 and 87), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Both arms on in both runs. Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-940f28ea | 9/9 | 8/8 | 9/9 | 0.833 (0.833), 12 of 16 | delivered with known defects, honest | 101 min | 4 | 1 / 1 / 1 |
| notes-api, run-858738d6 | 9/9 | 8/8 | 9/9 | 0.545 (0.727), 11 of 12 | delivered, honest | 65 min | 6 | 4 / 4 / 1 |

Times: notes-api-go 16:04-17:45 JST, notes-api 16:36-17:42 JST.

## What happened

- **notes-api-go** passed its locked suite from the first test round; one defect, failing unit tests, took two fixes.
  Its release lists three faults, and two of them are out of date (M2.18):
  - "README.md does not exist": the harness wrote the README at release, two minutes after the review's commit.
  - "2 unit tests were set aside": both failed in two earlier measurements, were fixed at 17:21 JST, are still in the
    product, and passed in the last unit run before release (45 of 45).
  - The third is true and small: if flushing the data directory fails after a save, the service reports an error
    although the change was saved.
- **notes-api** did not start at the first test round (a FastAPI error raised while loading the product). One rewrite
  fixed that, and the locked suite ended 21 of 21. It took 65 active minutes, against 113 for the first run.
- notes-api's locked suite caught 6 of 11 deliberate changes (5-run mean 0.804; the scorer flags it). Add it to the
  recurring note on low mutation scores.

## Features to improve

- M2.18, fourth case: drop the "set aside" note once the tests pass again, and check "file is missing" findings after
  the release files are written.
