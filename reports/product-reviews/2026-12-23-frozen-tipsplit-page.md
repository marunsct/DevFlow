# tipsplit-page (ARM 15), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 57de4b64 (one version), LF.2338 on. Ran wholly at ten
runs at once (12:38-15:14 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| tipsplit-page, run-a6f12b05 | A, E | 9/9 | 5/5 | 6/6 | 0.833 (1.0) | 156 min |

## What worked

- The page passes every hidden, quality and capability test; the locked suite passed 15 of 15 at release.
- Arm A offered 2 tests before the last lock and kept both, raising the locked suite's score from 0.9 to 1.0 over 10
  conclusive changes. Few wasted calls: tool failures 1.9%, no identical calls, no reply lost to length.

## What did not

- **The suite was locked with eleven review notes open**, even with arm A on. Among them: no test clears Bill after a
  valid entry (the brief's first invalid case), the empty Tip % case is never asserted from the page, "works without a
  server" is untested, results are read with `toContainText` so extra text passes, and only Bill is typed key by key.
  Arm A's two tests closed part of the gap, not the notes. This is item 1 again.
- The UI/UX specialist's adopted advice (browser evidence, UX-9) was still not built after its one send-back, and two
  design-review findings were left open (page lines naming a control by a word that is no ARIA role; the specification
  contradicting itself on "0.00").
- LF.2338 rewrote 3 failing unit test files beside a green suite and put all 3 back; one unit test was set aside. One
  defect was left open (five-run mean 0.2).

## Added value

A correct page. Arm A helped where it reached, but the lock still takes open review notes; the run's mutation score
looks better than its suite, which leaves several of the brief's stated cases unasserted.
