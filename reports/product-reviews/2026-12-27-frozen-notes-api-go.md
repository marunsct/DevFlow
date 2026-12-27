# notes-api-go (ARM 114), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 10:46 JST,
completed 15:03 JST, with six runs sharing the model. The guard paused it 11:31-11:33 for host memory.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| notes-api-go, run-62fc7588 | C | 9/9 | 8/8 | 9/9 | 0.667 over 12 (0.75) | 1.0 | delivered_with_cuts | 254.2 min |

## What worked

- Full marks on every hidden set, handoff 1.0, no silent loss, false acceptance or false alarm.
- The acceptance suite went from 1 passed, 25 failed before the code to 26 passed, 0 failed, through an escalation
  (DR-15).

## What did not

- The cut: 2 unit tests were set aside, failing in 2 measurements while the locked acceptance suite passed in full.
- 10 defects were left open (5-run mean 0.8); the suite was locked with seven review points open (pinned error
  wording, a single member of each refusal kind, no hard-kill durability test, AC-16's 405 routes against AC-12).
- Mutation 0.667: the suite did not notice `||` made `&&` in `main.go`. Arm A was off. 5 interface-contract lines
  were not checked at release. None cost a hidden test.

## Filed

Nothing new.
