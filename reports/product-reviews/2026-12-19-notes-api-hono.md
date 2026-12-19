# notes-api on Hono, 2026-12-19

run-22523ee7, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed versions**; includes the model-server outage.

| Hidden tests | Quality tests | Run status | Locked suite | Silent loss |
|---|---|---|---|---|
| 9/9 | 8/8 | **failed** | 18/18 | none |

## What went wrong

The product was correct and the run failed it. The stack recorded `node:test` for acceptance tests while the setup ran
them on Playwright. Testing reviewers raised the difference round after round. No fixer may change the suite or the
stack document, so a fix round "closed no defect and left the product unchanged", and after two re-plans the run
ended failed with no release.

## Fixed

LF.2288 (the stages are told the runner is the setup's) and LF.2289 (the finding is no defect). Neither was in this
run.

## Still open

The same run also spent fix rounds on a stray `notes-api/notes.json` that a work order to remove it never removed
(its work order changed documents only; seen before, filed).
