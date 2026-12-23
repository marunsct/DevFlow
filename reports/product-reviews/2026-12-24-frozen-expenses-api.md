# expenses-api (ARM 63), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), c25e5891 throughout. LF.2338 on. Ran at ten runs at once
(06:03-08:53 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| expenses-api, run-b954ed77 | A, E | 10/10 | 6/6 | 7/7 | 0.917 (0.917) | 170 min |

## What worked

- Full marks everywhere, and handoff 1.0.
- Arm A offered 8 tests over three rounds before the last lock, and kept 5. The other 3 were refused because they
  noticed no change. On 10 conclusive changes of 11 tried, the suite went from catching 0.6 to all of them, the
  seventh such lift tonight.

## What did not

- One locked test, on keeping each category spelling apart in the totals, was moved under dispute.

## Added value

A correct service with a strong suite. Arm A again lifted the suite strength.
