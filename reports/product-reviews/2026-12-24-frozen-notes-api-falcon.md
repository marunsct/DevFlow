# notes-api-falcon (ARM 37), 2026-12-24

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, sealed (U2), 1c95d483, then b8430861 from 00:35 JST (LF.2369;
`mixed_versions`). LF.2338 on. Ran at ten runs at once (20:51-01:01 JST).

| Run | Arms on | Hidden | Quality | Capability | Mutation (with unit tests) | Wall |
|---|---|---|---|---|---|---|
| notes-api-falcon, run-64b7f172 | none | 9/9 | 8/8 | 9/9 | 0.333 (0.333) | 250 min |

## What worked

- Every hidden, quality and capability test passes, handoff 1.0.

## What did not

- The suite proved little: mutation 0.333 (five-run mean 0.593), and the unit tests added nothing because they never
  import the served package (`notes_api`): they test other code. Three changes to `app.py` and `store.py` went
  unnoticed by every locked test.
- Seven review notes open at the lock (a list that reads its own notes only, unknown ids as `999999`, a health answer
  of `{}` passing). AC-15 (the start line) shipped deferred.
- Tool failures 7.3% (five-run mean 2.3%): builder edits refused by the harness's own guards (an ambiguous find
  appearing 19 times, edits that would leave `_encode` undefined) and testing-role command mistakes (`bash`, a whole
  command line in one string). The guards held; the model kept trying the same shapes.
- At release a harness probe found that 16 creates sent at once are not each kept. The product serves through
  `wsgiref.simple_server`, a development server. Four defects left open.

## Added value

A correct service under a weak suite and unit tests aimed at the wrong module. The unit-test-target note ("Code the
product does not run") is worth counting across the week's runs after it.
