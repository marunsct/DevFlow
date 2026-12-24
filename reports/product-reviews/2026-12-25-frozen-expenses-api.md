# expenses-api (ARM 165), 2026-12-25

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at eight runs at once
(01:22-02:30 JST).

| Run | Arms on | Hidden | Quality | Capability | Active |
|---|---|---|---|---|---|
| expenses-api, run-6c0de5c6 | A, C | 0/10 | 0/6 | 0/7 | 67 min, **failed** |

## What failed

- **The worker process running it was killed for memory** in `acceptance_review_2`, before its routes were built, so
  every hidden test found no expenses route: the fifth such kill of the night, with the Docker VM at
  0.7 GB available (plan item 26). Left failed, not resumed. Two other runs were paused straight after to stop the
  losses.

## Added value

None: the 0/10 measures the machine's memory, not the harness. The week's two earlier expenses-api runs scored 10/10.
