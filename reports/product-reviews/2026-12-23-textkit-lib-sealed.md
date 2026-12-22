# textkit-lib, 2026-12-23 (shakedown, sealed)

run-bce3a49a, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **First sealed run** (U2: each command in a container
of its own), with arms A, C, D, E and LF.2338 on. Started 02:34 JST, finished about 04:00 JST, wall about 90 minutes.
Mixed versions (the 03:41 deploy of LF.2364).

| Hidden tests | Quality tests | Capability tests | Mutation | Handoff | Silent loss |
|---|---|---|---|---|---|
| 8/8 | 7/7 | 7/7 | 1.0 (10 of 10) | all present | none |

## What worked

- **Sealed containers did not get in the way.** Venv, installs, unit and acceptance runs all ran in their own
  containers; pytest was installed through the egress proxy; JUnit reports were written and read. The broker
  refused nothing.
- A perfect product. Every hidden, quality and capability test passed, and the mutation score was 1.0, the best of the
  night.
- Arms: D (unit tests run when written) and E (the specification sized to the brief) fired. A (the suite strengthened
  before the lock) and C (a finding closes on a failing check) were reached but did not fire. A acts on the way to
  release, and this run reached release through an escalation.

## What did not

- **A wrong locked test drove an escalation.** One parametrised test asserts `word_count("a\t\tb") == 3`. The dispute
  judge called four such rows wrong but they were past the reclassification cap, so AC-2 and AC-7 were deferred and the
  run escalated. Five locked tests were reclassified in the end. The verdict was "delivered with cuts", honest, for a
  product that passes everything.
- The suite's repair ran out of rounds without the writers changing the tests sent for repair.
- Identical repeated tool calls were at 4.0% against a 5-run mean of 0.9%. 7 defects left open against a mean of 3.

## Added value

A strong first sealed run. The loss is filed item 4 in `docs/improvement-plan.md` §3.00 (a test judged wrong stops
driving fix rounds). It also suggests that the dispute cap is too tight when one parametrised test fails on many rows.
