# openhours-lib and tipsplit-page (Measure run 2, arm lines 96 and 100), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). Not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| openhours-lib, run-af434eb7 | 10/10 | 5/5 | 7/8 | 0.833 (0.833), 12 of 12 | delivered with known defects, honest | 207 min | 7 | 2 / 0 / 4 |
| tipsplit-page, run-6170fd2d | 9/9 | 5/5 | 6/6 | 0.833 (1.0), 12 of 12 | delivered, honest | 87 min | 3 | 1 / 1 / 0 |

Arms: openhours-lib had both on; tipsplit-page had both off.
Times: openhours-lib 19:20-22:47 JST, tipsplit-page 21:34-23:01 JST.

## What happened

- **openhours-lib: a real bug came from the specification.** It looks only seven days ahead for the next opening. If a
  shop's one open day falls on a holiday, it answers None, although the shop opens the week after. The brief asks for None
  only when a shop is being renovated. The specification chose the seven-day limit itself, so the locked tests and the
  reviews all agreed with it. Only the capability check noticed.
- Most of its 207 active minutes went on the wrong test described under M2.21: the product was right, the sprint was
  planned again, and the second dispute corrected the test at 22:18 JST.
- Its open findings are true, unlike those of several runs today: the README and the interface contract promise the
  messages "unknown day name: Monday" and "invalid segment: ...", and the library raises others.
- **tipsplit-page** passed its locked suite in full and was accepted at 22:38 JST. It was held because the README named no
  line that starts the page, and released 22 minutes later (M2.29). It took 87 active minutes against 49 for the run
  reviewed earlier today.

## Features to improve

- M2.31: a limit the specification adds on its own should be checked against the brief's words before the suite is
  written from it.
- M2.21 and M2.29 as filed.
