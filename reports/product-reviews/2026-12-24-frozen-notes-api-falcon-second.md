# notes-api-falcon (ARM 54), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2); b8430861, then c25e5891 from 02:18 JST, before its stack
setup (`mixed_versions`). LF.2338 on. Ran at ten runs at once (02:08-06:02 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-falcon, run-68d486e4 | A, C, D, E | 9/9 | 8/8 | 9/9 | 0.75 (0.833) | 234 min |

## LF.2370 held

This is the first run to finish whose Python setup was made after LF.2370. Its virtual environment links to
`/usr/bin/python3`, the image its setup record names, and the run had no `.venv/bin/python: not found` error.
Before the fix, notes-api failed 0/9 on exactly that.

## What worked

- Full hidden, quality and capability marks, and handoff 1.0.
- Arm A offered 4 tests before the last lock and kept all 4. On 10 conclusive of 11 changes tried, the suite went
  from catching 0.6 to all of them.
- Arm D sent 3 test files back at writing, and all 3 were fixed there.
- The final mutation score is 0.75, against 0.333 for the week's first falcon run (ARM 37, no arms on).

## What did not

- One locked test, on `DELETE /notes` answering 204 or 404, was moved under dispute.
- At release, the harness gave `start.sh` a default `HOST` the product's own file left out.

## Added value

It confirms LF.2370 on a finished run, and is a second clear case of arm A lifting suite strength tonight.
