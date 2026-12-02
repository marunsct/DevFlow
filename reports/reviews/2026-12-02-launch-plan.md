# Launch plan (12-02): the four Fable 5.2 reviews merged

Sources: `2026-12-02-launch-readiness.md`, `2026-12-02-agent-roles.md`, `2026-12-02-web-research-and-lookups.md`,
`2026-12-02-quality-operations-measurement.md` (all in this folder). Where they disagree this plan says which one it
follows and why. Dates are JST.

## 1. What launch means, and the scope

The owner's 11-18 definition: a private, self-hosted, single-tenant beta for 5-10 users. **Scope: small briefs on
the supported Python and JavaScript stacks.** Medium and large briefs are off the critical path: 0 of 5 medium runs
since 11-22 converged (8.5 hours to 2+ days each, about 95 slot-hours); a brief that does not fit gets an honest
"not deliverable" with its accepted sprints delivered, not a 2-day wait. All four reviews agree on this.

Earliest honest dates: first invited users Thu 12-10 if the release-candidate batch passes first time; Tue 12-15 if it
needs one fix round (launch-readiness review, quality review: 7-10 days).

## 2. Why the evidence is not yet enough (what the plan must fix first)

- 26 of 28 small runs passed all hidden tests (95% interval 77-98%), but the 14 families are about six distinct
  briefs scored by the same 53 hidden and 41 edge tests that fixes were derived from; the held-out `shortlinks-api`
  has no scored run; every benchmark brief spells out its interface, a customer's will not.
- The verdict is the weakest instrument: 13% of "delivered" runs in 14 days had lost a hidden test or an edge; 50% of
  "not deliverable" had lost nothing; `silent_loss` ignores edges.
- The build measured (18602eb) is not the build deployed (about 60 fixes since); no tag, no release branch.
- A delivered product's own README start line fails as written; one Java product shipped 20 failing unit tests.

## 3. Work, in order (P = can run in parallel)

### Phase 0, 12-02 to 12-04: the blockers (each a general fix with a fail-on-old test)
| # | Item | Source | Effort |
|---|---|---|---|
| L1 | Verdict honesty computed by the scorer: `silent_loss` counts edges; a failed edge is named in the verdict and release gaps; a pass rule with zero silent losses | quality, readiness | 1 d (P) |
| L2 | Held-out set, sealed: run `shortlinks-api` now; add three briefs written the way a customer writes (vague, no Interface section); never used for fixes until the RC | readiness, quality | 1 d (P) |
| L3 | Intake fit check (size, stack, criteria count) and a whole-run budget; a brief past the envelope, or a run past the budget, ends as "not deliverable" with the accepted sprints delivered (partial delivery) | readiness, quality | 2 d (P) |
| L4 | Stranger replay as a release gate: start the delivered product from its README alone and run its CI file; fail the release when either fails (the README start line, unset data folder, failing unit tests in CI) | quality | 1 d (P) |
| L5 | Notifications required and a deadline on every review gate (a gate that waits 9.5 hours is a defect); a host watchdog outside the chat session | quality | 1 d (P) |
| L6 | Blocking findings carry a runnable check that the harness runs, or they do not block (false blocking findings: 4 on the medium run, the contradiction check 31 of 31 false, milestone "changes required" on 5 of 8 delivered sprints) | roles | 2 d |
| L7 | Release verifier: a role that reads only the brief and tries the delivered product, and a verdict computed from it | roles, quality | 2-3 d |
| L8 | Prompt and seed conflicts (ten cited, eight changes: the lead copies the contract into every work order; "tests contract first" against a tester that cannot touch product code; seed rows naming tools the image lacks) | roles | 1 d (P) |
| L9 | Drafted manifests write ranges, not exact pins; the pack-declared older-line name refused at the write; the two doc faults (done today) | web | 1 d (P) |
| L10 | Release engineering: tagged `release` branch, `loop.sh rc` and canary commands, products and transcripts in the backup, production settings checked by `loop.sh ready` (`ENV`, empty encryption key), run queue instead of refusing a third run | quality | 2 d |

L1-L5, L8, L9 first (all small, parallel builders in worktrees); L6, L7 after; L10 alongside.

### Phase 1, freeze and release candidate, 12-04 to 12-08
- 12-04: freeze, tag. No fix goes in except one that changes a result.
- 12-05 to 12-07: RC batch, about 39 runs (ten supported families plus the held-out set, three each; about 41 hours),
  scored by the new verdict. Pass rule: no silent loss; hidden-pass at or above the agreed floor per family;
  stranger replay passes on every run. The audit agent observes only.
- 12-08: go / one more round. Fixes after the tag go to the next version.

### Owner actions (I cannot do these)
1. Confirm the small-only scope and the 12-10 / 12-15 target.
2. Take the operator login out of tracked `docs/HANDOVER.md` and rotate it (I will move it to an untracked file once rotated).
3. Choose a licence (none exists).
4. Provide notification targets for review gates (L5).
5. Decide the hosted arm: hosted architect, QA lead, verifier and the third attempt at a stuck defect would cost about
   $0.10 a run on Haiku 5.5, $1.97 on Sonnet 5.5, $3.94 on Opus 5.5 (batch mean tokens; large runs 3-4 times that).
   Check first that the provider layer adapts to models that reject forced tool choice.
6. PF.1 (182K slots on the model servers) is the cheapest first experiment for the medium brief; it changes the owner's servers, so it is the owner's call.

## 4. Cut and defer (all four reviews, and where they disagree)
- Stop plan sections 3.0-3.6 until the tag; defer the roughly 90 switch off-arms, premium-bundle arms and the KG/DX/IK/HK/WS work; drop the 21 unbuilt HR2 switches, the untriggered 3.6 rows, `QA_PROMPT_TRIMMED`.
- Web research: harness-run lookups only, from an allowlist; the model's own browsing stays off the critical path (it made 0 web calls in 26 runs). Park API cards, the browser fallback, a paid search key.
- Ablations (scrum master, advisors and advice review, architecture reviewer: 13% of model time with no result-changing value on small briefs) run after the tag, one at a time.
- Do not flip `REVIEWS_WITHOUT_REASONING` or `NEAR_GREEN_REPLANNED_ONCE` between the batch and the RC. Leave `graph/workflow.py` alone until the tag (76 commits in two weeks).
- Disagreement: the quality review would not use the Measure batch as RC evidence and would not re-run only failed families; the roles review would use one Measure batch as RC evidence. This plan follows the quality review (the RC batch above is new and uses the tagged build).

## 5. After launch (not on the critical path)
Scored medium benchmark; three cheap medium experiments (fast mode, 182K slots, hybrid hosted judgement) before any sixth medium run; size-triggered decomposition of the lead (outline plus per-work-order detail, delta re-plans, suite repair by file, test-round triage by failure group); the ablations; per-stage model map (`judgement_model` serves 14 stages today).

## 6. Top risks and their early signals
1. Fitting to the 14 tuned families: watch the held-out run results from day one.
2. A wrong product called "delivered": watch silent losses per RC run and the verifier's disagreements.
3. Shipping an unmeasured build: the tag and the rule above.
4. "Unattended" runs that needed the audit agent: count interventions per run in the RC.
5. A first brief that is a medium one: the intake fit check and the budget.
