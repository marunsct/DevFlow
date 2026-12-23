# CAP medium-1, chained parts on, 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64, then 1c95d483 from 19:23 JST (LF.2368;
`mixed_versions`). Capability lane, `MEDIUM_BRIEF_AS_CHAINED_PARTS` on, LF.2338 on. Started 11:39 JST, mostly at ten
runs at once; ended 19:52 JST on the run budget.

| Run | Hidden | Quality | Criteria proven | Mutation (with unit tests) | Handoff | Wall |
|---|---|---|---|---|---|---|
| medium-1, run-b607332b | 17/17 | 6/6 | 16 of 32 (sprint 1 of 2) | 0.25 (0.583) | 0.75 | 493 min |

## What worked

- **A partial delivery that holds what it claims.** The run ran past its 480 active minutes, so sprint 2 was not
  started; sprint 1 was accepted and its product (commit 831b901) is the download. It passes all 17 hidden tests and 6
  of 6 quality edges, and the locked suite passed 21 of 21.
- The budget did what it is for: no work started past the limit, and the delivery states which 16 criteria are proven
  (AC-1 sign-up and sign-in, AC-4 priorities, AC-31 migrations among them) and which 16 are not.

## What did not

- Half the brief was never built. The hidden tests passing in full says they sample what sprint 1 covered, not the
  whole brief; this rig's hidden score alone overstates a partial delivery.
- **The locked suite caught only 0.25 of the code changes** (0.583 with the unit tests), the second lowest today (expenses-api 0.167).
  21 defects were left open, among them the run's own "the product's foundation does not hold" raised in both rounds.
- A blocking milestone-review finding (stored data destroyed) was still open at release; five milestone-review
  findings were recorded as risks, not fixed. Handoff 0.75: data shipped with the product and no CI file.
- Identical calls 5.4%. Ten runs at once stretched the run: the architect alone took over an hour.

## Added value

The first chained-on medium run of the frozen week: a working, honestly labelled half product inside the budget. One
run cannot say whether chaining helps; that needs the medium-1 chained-off turn. Until then the useful finding is that
the medium rig needs a criteria-proven measure beside its hidden score.
