# csvsum-cli (ARM 45), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); 1c95d483, then b8430861 from 00:35 and c25e5891 from
02:18 JST (`mixed_versions`). LF.2338 on. Ran at ten runs at once (23:31-06:15 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|---|
| csvsum-cli, run-a9c7701c | C, D | 9/9 | 6/6 | 6/6 | 0.818 (1.0) | 0.833 | 403 min, **failed** |

## What happened

The product is correct and its suite is strong, but the run ended failed. It reached 393 active minutes against the
360-minute budget for an amber brief, so no new work was started. This is the second correct product of the night
lost to the whole-run budget (item 20).

The time went to the model. It was busy 95% of the run, over 412 calls and 1.6M output tokens, 73% of them reasoning.
The run went through five acceptance disputes before its suite was locked. Later, its technical lead spent over half
an hour grepping the README for column alignment (item 18). With ten runs sharing the server, each call waited about
1-3 minutes.

## What did not

- Arm D checked 2 test files at writing and sent both back; both were fixed there. Arm C never fired.
- Handoff scored 0.833, short of 1.0.

## Added value

A strong product lost to the clock. Items 18 and 20 together explain most of it: planning stages that investigate,
and a budget that counts time queued behind other runs.
