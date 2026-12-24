# shortlinks-api (third frozen run, ARM 82), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891. LF.2338 on. Ran at ten runs at once
(14:36-18:48 JST). The file is named "-second" because it is the second shortlinks-api review dated 12-24.

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Active |
|---|---|---|---|---|---|---|
| shortlinks-api, run-a326c472 | C | 8/8 | 4/4 | 7/7 | 0.25, thin: 4 conclusive (1.0) | 251 min |

## What worked

- Full hidden, quality and capability marks, and a "delivered" verdict that the score agrees with. Handoff scored 1.0.
  The locked suite was 20 passed / 0 failed.

## What did not

- **251 active minutes, past the 240-minute green band.** It still finished, because the budget is read only when
  work is handed on to new work. Its time went into a long architecture stage, six test rounds, and a second plan
  from the technical lead that was sent back three times. The technical lead's requests grew to about 186k tokens,
  at the edge of the request budget. One reply was lost to length (4% of output), and three fixes were reverted
  (a 5-run mean of 0.4). Under the paced clock (item 20, built, not deployed) waiting on a model shared by ten runs
  would not count. That is the case item 20 is for.
- **The scored mutation is thin:** only 4 of 6 changes were conclusive, at 0.25 without unit tests and 1.0 with them.
  The unit tests carry this product's guard. Arms A and D were off.
- From 15:58 to 18:25 JST a stale marker from the memory-killed run (item 28) held back about one model slot from
  every live run. This run was live through all of it.

## Against the other frozen shortlinks-api runs

run-0df10246 (arms C and D, 185 min) and run-5b1f7976 (arms A and E, 270 min) both scored 8/8, 4/4 and 7/7. All three
pass. Two of the three ran past 240 active minutes. This family is the clearest case for the paced clock.
