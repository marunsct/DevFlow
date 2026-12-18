# Medium run (hosted primary model), run-cbe97dcc: failed at sprint 1

Run started by the owner 12-17 ~10:57 JST on the task-dashboard medium brief with a hosted Anthropic model (answered_by claude-sonnet-5). CORRECTION (19:55 JST, from the transcript): until 13:37 JST every one of 272 model responses came from the hosted model, fix stages included; the local model answered only afterwards (85 responses), after the harness fell back to it. Credit $95; ceiling raised from 8 to 95 (the owner, 11:02).

## What happened
- 10:57-13:37 JST: planning, build (specialists) and sprint 1 fixing on the hosted model. Spend $67.40 of $95 by 13:37.
- 13:37: stage defect_fix_1_0 sent calls to the local server, which refused a forced tool call with 400 "tool_choice must be auto or none"; the run failed. Fix built (branch `fix-forced-tool-choice-wording`, commit 056845ba), not deployed.
- 18:51: resumed by the owner's word. It went past that call (no 400 again; the server answered 200) and ran test rounds 0-2 for sprint 1.
- 19:25: failed again with "Not deliverable: sprint 1 ... is the foundation later sprints build on", because the foundation smoke check failed where one record of the main resource is made: `POST /api/v1/auth/refresh` answered 401, and the acceptance tests AC-1 and AC-8 (registration and authentication) could not pass.

## Product review
- The fixer spent 60 model calls across attempts and "closed no defect and left the product unchanged" (its own words in the defect ledger); one attempt recorded nothing at all. A near-green suite was re-planned once and escalated to a person.
- What really happened (audit log + transcript, 12-17 JST): the run was started 10:53 on the hosted model and pinned to it (10:53:12); the global settings were switched to the local model at 10:55; the run was UNPINNED from the account `admin` (the UI) at 13:36:49, ten seconds before the failure. Unpinned, its next request followed the settings, i.e. the local model; the local server refused the stage's forced tool choice and the run failed at 13:37. It was not a fallback after a hosted error (the last hosted reply, 13:36:54, was fine). An earlier version of this review blamed a hosted-to-local fallback; that was a guess and wrong.
- After the resume (18:49-18:51) the run was still unpinned, so it ran on the local model (85 of 85 calls); the 18:59 re-pin pinned it to the local model. The second failure (19:25) is the local model failing on a defect the hosted model had been fixing. Resume does not change the model.
- The foundation smoke failure itself (`POST /api/v1/auth/refresh` refused the token sign-in had just given, 13:35) was found by the harness and was being fixed by the hosted model when the unpin happened.
- Harness findings (built on branch `hosted-run-keeps-its-model`, bd8c0554, not merged): a server that takes only auto/none tool choices is offered the tool instead of killing the stage; a pin to a hosted model saved as a build profile takes that profile's provider; the transcript notes a model change.
- Not built: applying a server's saved diagnosis when the model changes mid-run; a confirmation on the one-click pin switch in the run list (`langchain-ui/src/components/ModelPinSwitch.tsx`).

## Decisions
- Resuming again is pointless: same state, same fixer. A new hosted run would need more than the $27.60 left (the first used $67.40 before sprint 1 finished); the owner said to start no second run if the first consumed the credit. Not started.
- A candidate for the next hosted trial, if the owner wants more data: route the stuck-defect fix stage (after two failed fixes) to the hosted model, which the hosted-test plan (owner-decisions 4, 2026-11-18) already names.

## Filed (one occurrence each)
- Hosted path loses the framework-instruction lookup (404 on `/chat/completions`).
- Hosted path caches little (9% of 29M input tokens): fix built on branch `prompt-cache-fix` (079571bd).
- Specialist back-and-forth in the build stage re-sends large prompts (about $0.5 a minute at its peak).

## Update 12-18 09:06 JST: the resume on Sonnet ran out of credit

- Pinned to claude-sonnet-5 (saved build profile, provider anthropic) and rewound to `defect_remediation` of sprint 1 at 08:12 JST, after the 12-18 08:10 deploy (LF.2268, LF.2272). All 15 model responses after the resume were Sonnet's; the only errors were the filed framework-instructions 404s.
- It got through the sprint 1 defect fix, a technical-lead pass and `test_round_0`, and was in `test_round_1` at 08:52:31 JST when Anthropic refused with "Your credit balance is too low". The run's own cost estimate was $88.21 (ceiling $95, so the harness ceiling had not triggered). The provider's balance was lower than the $95 total; the estimate and the balance differ.
- The run is `failed` with the harness's "quota or credit used up" message and stays at its last checkpoint; nothing in the product failed. The sprint 1 foundation smoke (the earlier local-model failure) was not reached, so this attempt neither confirms nor clears it.
- Resuming needs funds added on the provider's side: the owner's action. No second hosted run was started. After funds are added: `loop.sh resume run-cbe97dcc-2468-47b9-8c20-0b27d9535d6e` (the pin is still on Sonnet).

