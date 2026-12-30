# notes-api-ruby (Measure run 2, queue line 30), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Arms: LF.2338 and the two-rounds stop
both on. Ran 03:45 to about 05:48 JST, alongside five other runs.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|---|
| notes-api-ruby, run-f2f8e3bc | 9/9 | 8/8 | 9/9 | 0.417 (0.5), 12 of 12 | 1.0 | delivered, honest | 124 min (78 / 45) | 6 | 3 / 2 / 3 |

## What happened

- Delivered outright with full marks. The locked suite was green (18 tests). The defects raised were a missing or empty
  title that was not refused (AC-13/AC-18) and a unit test on the response's Content-Type. 2 defects were fixed and 3 left open; none failed a locked test at release.
- The mutation score of 0.417 (5-run mean 0.583) is the weak point. The locked suite and the unit tests together kill
  6 of 12 changes.
- The cached-token share was 0.84, the highest of the night's runs so far. 45 of 124 minutes were waits for the shared model.

## Features to improve

- None specific to this run. Mutation strength on service products stays a recurring note.
