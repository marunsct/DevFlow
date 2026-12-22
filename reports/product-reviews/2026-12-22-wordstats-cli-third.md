# wordstats-cli, 2026-12-22 (third run)

run-42d457ca, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, **LF.2338 on**. Finished 21:18 JST, wall 88 minutes.
Mixed versions (the 20:28 and 21:09 deploys).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 6/6 | all present | none |

## What worked

Verdict "delivered", in 88 minutes, with two defects raised and none reverted. The locked suite caught 7 of 8
deliberate changes (0.88). The early design escalation (one review, one revision) cost little; the unattended path
carried on.

## What did not

- **Four locked tests were reclassified under dispute**: JSON output against plain output, top-word ordering with ties,
  and two more.
- Three design-review "opposite things" findings were escalated, all restatements.
- Two interface-contract lines on reading standard input were not checked: the release gives a command no standard
  input.

## Added value

Correct and quick. The suite needed four repairs by dispute, a pattern across today's runs (dupes-cli 6,
fullstack-reading-list 6).
