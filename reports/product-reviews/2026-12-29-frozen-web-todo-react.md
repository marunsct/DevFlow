# web-todo-react (ARM 220), 2026-12-29

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Ran 08:57 to 10:59 JST
(it was paused with every other run from 10:11 to 10:28 JST on the owner's word).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| web-todo-react, run-67baa5d5 | D, E | 10/10 | 6/6 | 6/6 | 0.667 (0.75), 12 of 14 conclusive | 1.0 | delivered | 105 min |

## What happened

- Every hidden, quality and capability test passes, with every handoff check. No silent loss, no false alarm.
- Arm D (LF.2349) fired: 2 test files checked at writing; none failed to load, none was sent back. LF.2338 and arm A
  were not reached.
- The suite was locked with one interface-contract line uncalled by any test (`AC-13` the page heading), and six
  contract lines were not checked at release because they appear only once the page has records.
- Three design-review contradictions on "product code" (testing, deployment and configuration sections) were left
  open by an escalation. None cost a hidden test.
- Two development-only dependencies carry advisories (`parse5`, `tinypool`); neither ships.
- The scorer flagged three process regressions against the 5-run mean: tool failure rate 0.046 (0.014), redundant
  read rate 0.136 (0.023), identical call rate 0.028 (0.010).

## Filed

Nothing new: the outcome is clean and the open notes match known items.
