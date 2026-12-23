# numerals-lib (ARM 50), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), b8430861, then c25e5891 from 02:18 JST (LF.2370;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (01:02-02:32 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| numerals-lib, run-6d031d10 | A, E | 8/8 | 6/6 | 6/6 | 1.0 (1.0) | 90 min |

## What worked

- Full marks everywhere, and handoff scored 1.0.
- Arm A fired. Before the last lock it offered 2 tests and both were kept. On the 9 conclusive changes of 10 tried,
  the suite went from catching 0.889 to all of them.
- The run was built on a Python setup the harness proved itself, the case LF.2370 fixes. The run hit the broken
  virtual environment and an agent rebuilt it with `venv --clear`, so the bug cost it time, not its score.

## What did not

- Two review notes were still open at the lock. One test hardcodes the module path, though the brief leaves the shape
  open. One refusal test uses inputs the brief does not list (`None`, `[]`).
- 14 lines of the interface contract were not checked at release.

## Added value

A clean small library. It is one more data point that arm A raises suite strength when it fires.
