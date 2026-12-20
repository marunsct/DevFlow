# notes-api-ruby, 2026-12-20

run-7443dc3b, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, started on 4bd3b538. **Mixed** (several deploys into
it). Finished 11:27 JST.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | delivered with known defects | all present | none |

The first score showed 6/8 and a silent loss. Both losses were the scorer's: its fixture stopped reading the
service's output, so the service blocked (fixed: LF.2317; rescored).

## What worked

The product meets every hidden and quality test, and the locked suite (26 tests) caught 11 of 12 conclusive
deliberate changes.

## What did not

- A unit test that deadlocked was run again and again, about half an hour of one stage (fixed: LF.2315).
- The release lists a store-construction race as still open, although the product later put a lock around it: no
  later review read the file again.
- Several contradictions found at design review were left open.

## Added value

A working notes service in Ruby with start script, README and Dockerfile.
