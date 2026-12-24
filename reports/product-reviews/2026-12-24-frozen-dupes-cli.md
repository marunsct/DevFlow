# dupes-cli (ARM 112), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(10:13-12:42 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| dupes-cli, run-657eab29 | D | 10/10 | 5/5 | 10/10 | 0.667 (0.833) | 149 min |

## What worked

- Full marks on every hidden set, and handoff 1.0.
- Arm D checked 4 unit test files at writing: 3 were sent back and 2 fixed there. The unit tests add to the scorer's
  read (0.667 to 0.833).

## What did not

- Five design-review findings, each a place where the specification says opposite things (the `--min-size` option,
  network use, the build backend, what a duplicate candidate is, empty files), were left open by an escalation.
- Two locked tests (walking every folder, scanning a large file without holding it) were moved under dispute.
- Nine command lines of the interface contract were not checked at release: they name placeholders, not values.
- A change at `report.py` line 32 went unnoticed by the locked suite.

## Added value

A correct tool; the unit tests, checked as they were written, strengthen it.
