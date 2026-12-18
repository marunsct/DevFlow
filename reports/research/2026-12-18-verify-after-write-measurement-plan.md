# VERIFY_AFTER_WRITE: what it is, what it costs, how to measure it

2026-12-18, research (read-only). Data: the 55 scored runs of 12-17/12-18 (50 on 78e00d5a, 5 on 4b4a6c9d, all on
Qwen4 35B A3B GSQ-RCO), read from the transcripts in `langchain-worker-1`. No model request was made.

## Recommendation

**Do not spend runs on an on/off test. The switch is not off: it has been built in, and so always on, since
2026-10-29 (LF.439).** Every run scored since then had it on. It costs about one minute a run. Four later mechanisms
depend on it, so an "off" arm would measure all five together. At the scale we can afford, no score can show its
effect. Keep it on, close the item with this report, and file the corrections in section 4.

**Per-run switch: none.** A built-in fix ignores the run's own setting and the admin setting. Only
`VERIFY_AFTER_WRITE=off` in the worker's environment turns it off, and that applies to every run on the worker.

## 1. What it does

`src/app/graph/verify_after_write.py` (plan AY step 3, built 10-22; fix-log rows LF.195, LF.220, LF.320).
- In a defect-fix stage that uses tools (the agent loop), the harness runs the defect's own tests after each
  successful write.
- It adds one line to the write's reply: the tests pass now, or they still fail.
- It makes no model call. A stage gets at most 6 checks (3 for a mutation finding).

**Built on it:**
- `TESTS_REACHED_FIRST`: other tests that reach the changed files run first.
- `first_failure` (FX.7): a failing line also shows the first failure.
- `best_checkpoint` (A3): a passing version is kept and put back if the stage ends worse.
- LF.220: after two "pass" lines, only the answer is left.
- The mutation-finding line.

**The failure it targets:** a fixer that cannot tell whether its write worked. It spends calls re-running tests, or
carries on and breaks a fix it had made. In October, one fixer passed at call 20 and went on for 18 more calls.

**Why it looks off:** the module still says `ON_BY_DEFAULT = False`. LF.439 put the switch in `BUILT_IN` (now
`declare_switch(..., BUILT)`), and `switches._decided` returns on for a built-in fix without reading that default.
Checked in the worker: `enabled()` is `True`, and `VERIFY_AFTER_WRITE` is not set. `docs/PRODUCT.md` (line 641) is
right. The parallel-tool-calling report's "Built, off" row is wrong.

## 2. Can it be switched per run?

No. `is_on` checks `BUILT_IN` before the run's own setting.
- `SWITCHES_OFF="VERIFY_AFTER_WRITE" loop.sh bench` is accepted, stored on the run, and **silently ignored**: the run
  would be labelled an "off" arm while running with the switch on.
- The only lever is compose plus a worker recreate (a deploy). That turns it off for all runs at once, so the two
  arms cannot run side by side.
- A per-run arm would need it moved back into an operated group. That is against the policy that fixes which hold
  are built in.

## 3. How often it fires, and what it changes (55 runs)

| | Count |
|---|---|
| Fix stages / using tools / runs with any | 130 / 80 / 37 runs |
| Model calls in fix stages | 1,142 (0 to 74 a run) |
| Successful writes in fix stages | 216 (+13 refused or failed) |
| ... answered "pass" | 27 (15 stages, 14 runs) |
| ... answered "still fail" | 89 |
| ... answered by the mutation check | 63 |
| ... no line (the defect has no test of its own) | 37 |

**Next call after the line:**
- After "pass": a command 2 times (7%), the answer 10 times.
- After "still fail": a command 42 times (47%).
- After the mutation line: a command 35 times (56%).
- After no line: a command 14 times (38%).

**After the first pass:** a median of 2 more calls. 13 of 15 stages answered within 3 calls; two went on for 10 and
19. Ten of the 15 stages wrote again, and two of them broke their tests again. LF.220's answer-only notice fired 12
times.

**Cost:** a checked write returned in 20 s on average (median 4.7 s, p90 33 s); an unchecked one in 2 s. That is
about 54 minutes over 55 runs, **about 1 minute a run** (about 1% of active time).

**Reading:**
- The targeted failure is real but rare: only 15 stages in 55 runs reached a measured pass.
- After a pass line the fixer stops testing.
- The saving is at most one round trip per pass, about 15-30 calls out of 1,142 (1-3% of fix-stage calls).
- The "write, then run" round trips counted in the parallel-tool-calling report happen *with it on*: mostly after
  failing or mutation lines, or in stages it does not watch (builders, test rounds).

## 4. Measurement design

**Numbers that decide:** hidden score, quality score, silent losses, model calls per agent-loop fix stage (the
target), defect-fix minutes, defects left open at release, failed-call rate.

**Why a fair A/B test is not affordable:**
- Hidden score was full on 51 of 55 runs. A line in the fix stages cannot move it measurably.
- Fix-stage calls vary between runs by about 18 (standard deviation). The expected effect is 0.3-0.5 calls a run,
  which would take thousands of runs per arm to detect.
- The arms cannot run side by side, and the :2001 engine changed this week, so two arms in sequence would mostly
  measure drift.
- An off arm also turns off `best_checkpoint`, `first_failure`, LF.220 and the mutation line.

**Cheapest honest test (only if a number is wanted): a 4-run harm check.**
- Setup: one frozen SHA, at a run boundary with no run live, worker set to `VERIFY_AFTER_WRITE=off`.
- Runs: one each of fullstack-reading-list, isbn-lib, signups-api and guestbook-app (the most agent-loop fixing here).
- Comparison: on-arm runs of the same families on the same SHA (at least 2 per family from the ongoing four-run
  testing), not the 78e00d5a runs, which used a different engine.
- Stop the off arm at its first lost hidden test, or when fix-stage calls go above 1.5x the family's on-arm median
  (M15).
- **Keep it on** unless all four off runs match on hidden, quality and silent losses **and** use fewer fix-stage calls
  and defect-fix minutes. Even then the gain is about 1 minute a run, and `best_checkpoint` would need a new trigger
  first.
- It can show that turning it off hurts. It cannot measure the value. Cost: four slots and two worker restarts. Not
  recommended now.

**File for the next Fix batch:**
1. `loop.sh bench` (or the start API) should refuse a built-in switch name in `SWITCHES_OFF`/`SWITCHES_ON`. This is a
   measurement-correctness fix, with a fail-on-old test.
2. Correct the misleading `ON_BY_DEFAULT = False` and the parallel report's "Built, off" row and recommendation 3.
3. To cut more write-then-run round trips, study the 77 commands run straight after a failing or mutation line.

The analysis scripts (`vaw.py`, `vaw2.py`, `vaw3.py`) were piped read-only into `docker exec -i langchain-worker-1
python3 -` from the session scratchpad. They take run ids and can be re-run on any batch.
