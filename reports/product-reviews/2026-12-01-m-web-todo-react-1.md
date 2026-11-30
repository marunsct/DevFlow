# Product review: M web-todo-react 1 (11-30/12-01, Measure batch)

run-b49d9fdc-afa7-4ce5-b611-1a11e7e330ed. Qwen 3.6 35B on two llama.cpp servers, local model only, parallel
execution, harness frozen at 18602eb. 21:56 to about 01:30 JST.

## Score
| Measure | Result |
|---|---|
| Hidden tests | 10/10 |
| Brief's edges | 6/6 |
| Verdict | delivered with cuts: four criteria shipped as unproven although the hidden tests pass them |
| Locked suite | 16 passed, 1 failed; handoff 1.0 |
| Release | completed with 9 gaps |
| Time | 213 min wall (the previous web-todo run took 101); model busy 79% |

## What went wrong or cost time
- The drafted `package.json` dropped the template's test libraries and wrote a phrase as a version; installs and
  unit tests failed and fix batches were undone for the same 18 tests for about an hour (fixed by LF.1876-1879, not
  in this frozen version).
- One locked test failing left four criteria deferred as unproven.
