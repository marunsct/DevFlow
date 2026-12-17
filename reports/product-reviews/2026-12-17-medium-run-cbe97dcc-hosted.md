# Medium run (hosted primary model), run-cbe97dcc: failed at sprint 1

Run started by the owner 12-17 ~10:57 JST on the task-dashboard medium brief with a hosted Anthropic model (answered_by claude-sonnet-5). CORRECTION (19:55 JST, from the transcript): until 13:37 JST every one of 272 model responses came from the hosted model, fix stages included; the local model answered only afterwards (85 responses), after the harness fell back to it. Credit $95; ceiling raised from 8 to 95 (the owner, 11:02).

## What happened
- 10:57-13:37 JST: planning, build (specialists) and sprint 1 fixing on the hosted model. Spend $67.40 of $95 by 13:37.
- 13:37: stage defect_fix_1_0 sent calls to the local server, which refused a forced tool call with 400 "tool_choice must be auto or none"; the run failed. Fix built (branch `fix-forced-tool-choice-wording`, commit 056845ba), not deployed.
- 18:51: resumed by the owner's word. It went past that call (no 400 again; the server answered 200) and ran test rounds 0-2 for sprint 1.
- 19:25: failed again with "Not deliverable: sprint 1 ... is the foundation later sprints build on", because the foundation smoke check failed where one record of the main resource is made: `POST /api/v1/auth/refresh` answered 401, and the acceptance tests AC-1 and AC-8 (registration and authentication) could not pass.

## Product review
- The fixer spent 60 model calls across attempts and "closed no defect and left the product unchanged" (its own words in the defect ledger); one attempt recorded nothing at all. A near-green suite was re-planned once and escalated to a person.
- What really happened (transcript): the foundation smoke failed at 13:35 JST (`POST /api/v1/auth/refresh` refused the token the sign-in had just given). The hosted model's fix stage was working on it (three responses at 13:36) when a call errored at 13:36:59; the harness fell back to the local model with the hosted call's settings, which the local server refused (`unknown reasoning effort`, then `tool_choice must be auto or none`), and the run failed. That first failure was the harness's fallback, not the hosted model's ability.
- After the owner's resume at 18:51 JST every call went to the local model, not the hosted one (85 of 85), so the second failure at 19:25 was the local model failing to close a defect the hosted model had been fixing. The resumed run did not go back to the hosted model.
- Spend after the resume stayed at $67.40: every call after 13:37 went to the local model (8 requests, unpriced).

## Decisions
- Resuming again is pointless: same state, same fixer. A new hosted run would need more than the $27.60 left (the first used $67.40 before sprint 1 finished); the owner said to start no second run if the first consumed the credit. Not started.
- A candidate for the next hosted trial, if the owner wants more data: route the stuck-defect fix stage (after two failed fixes) to the hosted model, which the hosted-test plan (owner-decisions 4, 2026-11-18) already names.

## Filed (one occurrence each)
- Hosted path loses the framework-instruction lookup (404 on `/chat/completions`).
- Hosted path caches little (9% of 29M input tokens): fix built on branch `prompt-cache-fix` (079571bd).
- Specialist back-and-forth in the build stage re-sends large prompts (about $0.5 a minute at its peak).
