# notes-api-php (third frozen run, ARM 235), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(13:41-15:58 JST). The file is named "-second" because it is the second php review dated 12-24; the frozen week's
first php run (run-c48107f4) is reviewed in the 12-23 file.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| notes-api-php, run-6e804f5b | E | 9/9 | 8/8 | 9/9 | 0.75 (0.833) | 137 min |

## What happened

- **The run did not fail on its own.** At 15:58 JST the worker container hit its 8 GB memory limit and the kernel
  killed the pool process that carried this run. That was in the second sprint's testing, while phpunit was showing
  one failing unit test out of 32. The harness leaves a run whose process was killed for memory failed, so it was not
  resumed. Plan §3.00 item 26 covers this.
- Scored as it stood, the product is whole. All nine hidden tests, all eight quality edges and all nine capability
  tests pass, and the locked suite was 12 passed / 0 failed. Handoff was 0.875, missing only the CI file, because the
  run never reached release.
- LF.2338 rewrote one failing unit test file beside a green suite, and the rewrite was kept. Arms A and D were not
  reached.

## Against the other frozen php runs

run-c48107f4 (12-23) and run-6729b2e5 (12-24, arms C and D) both scored 9/9, with mutation 0.917 and 0.583. This
run's 0.75 lies between them.

## What to take from it

- Keep this run out of arm comparisons: its end was set by the infrastructure, not the harness.
- The failure is a capacity one (item 26): ten pool processes at about 3.5 GB under an 8 GB cap leave a margin that
  one growth spike used up. A sampler of the worker's memory now runs every 30 seconds to catch which process grows.
