# medium-2 chained, part 1 of the second chain (Measure run 2, capability lane), 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). `MEDIUM_BRIEF_AS_CHAINED_PARTS` and
`CHANGE_REQUEST_RUNS` on. The brief was cut into 3 parts (the transcript's `chained_parts` record says so): service,
accounts and the catalogue; orders over the catalogue; sales summary and the staff page. Part 1 ran 01:25-05:15 JST,
not paused. Part 2 (run-74fd7916) started by itself at 05:15.

| Run | Hidden (whole brief) | Quality | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|
| medium-2 chain part 1, run-a6db6725 | 11/20 | 5/6 | 0.5 (0.667), 12 of 13 | delivered (part 1's 15 criteria, 48/48 locked tests) | 230 min | 8 | 13 / 7 / 6 |

## What happened

- Delivered: its last test round measured 15 of 15 criteria passing (48 of 48 tests). This is the first medium-2 chain on this SHA past part 1:
  the first chain's part 1 died on AC-7 (the register route refused without a token, M2.8).
- The same failure showed again: in round 0 all 60 acceptance tests were answered 401. This time it was fixed. AC-15 (clerks
  cannot change the catalogue) was closed without a fixer.
- Against the whole medium-2 brief it scores 11/20. All 9 lost tests need orders, which are part 2's scope: taking stock
  off, refusing an order larger than the stock, order prices, cancelling, listing, the summary, an OpenAPI document
  with an `/orders` path, and a restart test that places an order. The scorer flags it as a silent loss and a false
  acceptance, because a part is scored against the whole brief (M2.6). Within its own part, it lost no test.
- 230 active minutes over 8 rounds, with 13 defects raised, is the cost of a part that holds the whole service and
  accounts.

## Features to improve

- M2.6: score a part against the criteria its part owns, as well as the whole brief, so a delivered part does not count
  as a silent loss.
- The chain's result comes with part 3. Score its last part against medium-2 when the chain ends.
