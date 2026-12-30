# expenses-api and medium-1 chained part 1, second chain (Measure run 2), 2026-12-31

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). expenses-api: queue line 32, both arms off,
04:52 to 05:52 JST. Medium-1 chained (capability lane): cut into 3 parts, part 1 from 02:52 to 06:01 JST. Part 2 (the page
a person uses) started by itself at 06:01 and is running.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active (paced / waited) | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| expenses-api, run-6562c512 | 10/10 | 6/6 | 7/7 | 0.5 (0.833), 12 of 13 | delivered, honest | 60 min (40 / 19) | 4 | 4 / 3 / 0 |
| medium-1 chain part 1, run-52cee7c8 | 7/17 against the whole brief | 3/6 | - | - | delivered with known defects | 190 min (130 / 60) | 6 | 5 / 4 / 0 |

## What happened

- expenses-api: clean, with full marks in an hour. The design went to escalation once.
- Medium-1 chain part 1 (the service, accounts and task records) was delivered in 190 minutes. That is faster than the
  first chain's part 1 (4.7 h), with 0 defects left open. Part 2 started by itself. This is the first medium-1 chain on
  this SHA past part 1 without a memory kill so far.
- It scores 7/17 against the whole medium-1 brief, against 12/17 for the first chain's part 1. The scorer marks it a SILENT
  LOSS, but several of the losses come from how this cut was made. Part 1 got `POST /tasks` and the single-task routes,
  while `GET /tasks` (the list, in the same brief line as its filters) went to part 2. The product has no list route,
  so hidden tests that read the list ("nothing is stored") are answered 405. Filed as M2.11. Scoring a part against its
  whole brief is M2.6.

## Features to improve

- M2.11 (new): a cut should keep a resource's plain list with its create.
- The chain's real result comes at part 3. Score the chain's last part against medium-1 when it ends.
