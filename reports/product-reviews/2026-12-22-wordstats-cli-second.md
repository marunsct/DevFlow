# wordstats-cli, 2026-12-22 (second run)

run-b59461d1, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 08:34 JST, 74 active minutes. Started after the
01:49 deploy and ran on it throughout (not marked mixed).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 8/8 | 6/6 | all present | none |

## What worked

Verdict "delivered". Every hidden and quality test passes and all 19 locked tests pass. The locked suite caught 3 of 3
conclusive deliberate changes.

## What did not

- The mutation check tried only 4 changes, 3 conclusive, so its 1.0 rests on very little.
- Thirteen lines of the interface contract were not checked at release (the harness could not run them against the product).
- One locked test was set aside as disputed (how a word is split and kept); both defects raised stayed open.
- Open points of the brief (the exit status of a good run, `--top N` larger than the word count, the displayed case of a
  word, `--json` and `--top` on standard input, an unreadable path) were settled by assumption.

## Added value

A small tool delivered in 74 minutes whose protection cannot be judged from four mutations: most of its contract lines
were never exercised by the release probes.
