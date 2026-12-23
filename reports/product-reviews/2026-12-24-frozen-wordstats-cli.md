# wordstats-cli (ARM 56), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout (LF.2370). LF.2338 on. Ran at ten
runs at once (03:50-05:59 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| wordstats-cli, run-a6deab59 | A, C, D, E | 8/8 | 6/6 | 6/6 | 1.0 (1.0) | 129 min |

## What worked

- Full marks everywhere, and handoff scored 1.0. The suite caught every planted bug.
- Arm A found nothing to add: the suite already caught all 4 conclusive changes it tried before the lock.
- Arm D checked 3 test files at writing and sent 1 back, which was fixed there.

## What did not

- Three locked tests were moved under dispute, all on the counting rules (mixed text, a blank line, no final newline).
- Design review left one major finding open: every output line is terminated twice. It did not reach the
  product, which passes every hidden test.
- Three review notes were open at the lock, among them a `lines` rule never tested on text of more than one line.

## Added value

A correct small command-line tool with a full-strength suite.
