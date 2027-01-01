# web-todo and league-api, second runs (Measure run 2, arm lines 88 and 91), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| web-todo, run-98d8c393 | 10/10 | 6/6 | 6/6 | 0.5 (0.833), 12 of 12 | delivered, honest | 119 min | 4 | 6 / 2 / 4 |
| league-api, run-4f1774eb | 9/9 | 6/6 | 7/8 | 0.5 (0.917), 12 of 12 | delivered, honest | 75 min | 3 | 3 / 1 / 0 |

Arms: web-todo had both on; league-api had LF.2338 on and the two-rounds stop off.
Times: web-todo 16:47-18:46 JST, league-api 17:44-18:59 JST.

## What happened

- **web-todo breaks a limit the brief sets (M2.28).** The brief says "Maximum 500 lines of code"; the product has 551
  (page, stylesheet and three scripts). A specialist found this, it was sent back once, and the release recorded it as
  an open gap but still called the product "delivered". Counted in a similar way, the first run's product has 534. The
  hidden tests do not check the limit, so neither run lost a mark for it.
- web-todo's locked suite went from 14 to 19 of 19. Four of the open counts are defects later closed by a test round.
  The locked suite caught 6 of 12 deliberate changes (5-run mean 0.75; the scorer flags it).
- **league-api** passed its locked suite from the first test round, in 75 active minutes against 162 for the first run.
- It lost one capability check: teams level on everything are listed with capital letters before small ones, where the
  brief asks for "name from A to Z".

## Features to improve

- M2.28: check a size limit the brief states by measuring it, and hold the release or say so in the verdict.
- Both runs add to the recurring note on low mutation scores of the locked suite alone.
