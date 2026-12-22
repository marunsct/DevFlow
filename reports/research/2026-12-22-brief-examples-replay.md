# Brief-only examples: the offline replay gate (arm B), 2026-12-22

Plan item 5 (`reports/plans/2026-12-22-combined-improvement-plan.md`): a reader shown only the brief writes black-box
examples, and the release runs them. It goes into the frozen week only if, replayed on stored runs, it catches **at
least 8** of the real hidden losses with **at most 3** false alarms on clean runs.

## Method
`scripts/bench/brief_examples_replay.py` (LF.2350) on the last 500 scores:
- **Lost runs:** all 20 with `0 < passed < total` and the bench's own brief.
- **Clean runs:** 50 that pass every hidden and quality test.

For each run it:
- writes examples from the family's `brief.md` on the local model, plus a blind second reading, cached per family;
- copies the stored workspace inside the worker and runs them there.

Two deploys (20:28 and 21:09 JST) recreated the worker mid-replay and deleted its staged script. The 43 runs that
broke were run again (22:04 JST).

## Result

| Pass | Lost runs | Caught | Clean runs measured | False alarms |
|---|---|---|---|---|
| first (27 runs measured) | 20 | 11 | 13 | 8 |
| rerun (43 runs) | 6 | 0 | 35 | 15 |
| **together** | 20 | **11** | 48 | **23** |

Losses were scored in both passes, so the 20 lost runs are counted once.

**The gate fails.** The reader catches enough losses (11 against the 8 needed), but raises false alarms on about half
of the clean runs (23 of 48 against the 3 allowed). `BRIEF_ONLY_EXAMPLES_AT_RELEASE` stays off and is not an arm of the
frozen week.

## Why the false alarms
The most frequent disagreements:
- **An interface the reader invented** (6 runs). `openhours.is_open` is not the name the product exposes. The brief
  states a behaviour, and the reader guessed a function name.
- **One exact format where the brief allows another** (hours-cli, 8 runs). For example, it expected "2.5" where the
  product prints "2:30".
- **Values it computed itself** (ISBN conversions and slugs), sometimes wrong.
- **Argument handling the brief leaves open**: an empty `--top`, a missing file.

Examples are written once per family, so a single wrong example becomes a false alarm on every clean run of that
family. That is stricter than a live run, which would write its own examples, but the causes above would recur either
way.

## What would make it usable (after the freeze, not now)
- Let the reader name only interfaces the brief names. Otherwise it should take the product's own interface contract
  for names, and the brief for behaviour.
- Compare values, not one spelling of them: `2:30` = `2.5` hours.
- Count a disagreement only when the brief states the output form outright.
- Replay again on the same 70 runs before any live arm.
