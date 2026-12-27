# web-todo-react second run (ARM 105), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 00:45 JST
12-27, completed 13:12 JST. At 01:15 the worker was killed by Docker VM memory (plan item 44); the harness's own
restart recovery resumed the run, and it finished from there.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| web-todo-react, run-849b91a9 | C | 10/10 | 6/6 | 6/6 | 0.583 over 12 (0.833) | 1.0 | delivered | 183.2 min |

## What worked

- Full marks on every hidden set, verdict `delivered`, handoff 1.0, no silent loss, false acceptance or false alarm.
- The run survived a worker kill: restart recovery picked it up and it delivered.
- LF.2338 fired once: a failing unit test file rewritten beside a green suite, kept.

## What did not

- The locked suite's mutation read is 0.583 (0.833 with the unit tests), below the first frozen run on this family
  (0.917, arm A on). Arm A was off here.
- The suite was locked with seven review points still open (AC-2/9, AC-3/10, AC-7, AC-12, AC-16 and two harness
  checks), and 7 interface-contract lines were not checked at release. None cost a hidden test.
- An escalation (DR-16) left a code-review finding with one fix pass and no second review.

## Filed

Nothing new: the worker kill is plan item 44.
