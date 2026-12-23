# web-todo (ARM 34), 2026-12-23

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483 throughout (not mixed). LF.2338 on. Ran at
ten runs at once (20:27-23:41 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| web-todo, run-ed1b966e | none | 10/10 | 6/6 | 6/6 | 0.75 (1.0) | 193 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0; the locked suite caught 9 of 12 changes and the
  unit tests the rest. No KPI past 1.5x its five-run mean.
- The design review's four contradictions (unit test, logic call, action handler, `file://` origin) were settled by
  design records before the build.

## What did not

- Three locked tests were reclassified under dispute (among them AC-10's edit-and-save and AC-16), so the suite that
  gated the release was weaker than the one locked.
- Seven contract lines (page status messages) were not checked at release; three defects left open.
- A development-only dependency (`parse5` 7.3.0) has a known advisory; it does not ship.

## Added value

A correct page with no arms on: the baseline the arm runs are measured against, and an ordinary one.
