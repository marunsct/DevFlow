# guestbook-app second run (ARM 280), 2026-12-27

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), cba9b18e throughout. LF.2338 on. Started 02:27 JST
12-27, completed 14:47 JST. It was one of three runs failed by the model server's "Inference failed" errors after the
03:03 host OOM (24 model errors recorded against a 5-run mean of 0); it was resumed at 10:39 once the owner had
restarted the model, and finished from there.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Verdict | Active |
|---|---|---|---|---|---|---|---|---|
| guestbook-app, run-7176c155 | E | 9/9 | 4/4 | 7/7 | 0.5 over 12 (0.667) | 1.0 | delivered_with_cuts | 374.3 min |

## What worked

- Full marks on every hidden set, handoff 1.0, no silent loss, false acceptance or false alarm.
- It survived the model outage: resumed and delivered.
- LF.2338 fired 8 times: 2 rewritten unit test files kept, 6 put back.

## What did not

- The cut: 1 unit test was set aside, failing in 2 measurements while the locked acceptance suite passed in full.
- The locked suite's mutation read is 0.5 (0.667 with the unit tests). Arm A was off.
- The suite was locked with review points open, among them AC-1 asserting a start-up line the brief never states and
  AC-9 reading the store's file by name. 5 interface-contract lines were not checked at release; 3 fixes were
  reverted (5-run mean 1). None cost a hidden test.
- 374 active minutes, much of it before the outage and after the resume, with six runs sharing the model.

## Filed

Nothing new: the outage is the 03:03 host OOM already recorded in STATE.
