# Fable deep review, 2026-12-10 (owner request 12-10: once every family has 2 runs)

Written for: the owner and the next session that works the plan. Four Fable reviewers read the 15 scored runs on harness 15fb1e8 (ledger rows, hidden-test results, delivered products, 2,122 model calls and 1,799 tool calls of transcripts). Their full reports are in `reports/reviews/2026-12-10-fable-deep-review/` (angle-quality, angle-waste-and-tokens, angle-agents-and-tool-calls, angle-process-and-release). No hosted reference builds were made (they cost hosted tokens; the quality angle judged by reading).

Limits that apply to every finding: one model, one day, every run scored all hidden tests, so none of this set can show whether a cut loses quality. Everything that removes model work is therefore measure-first. Nothing here changes the harness during the count.

## Answers to the owner's questions

1. **Are the delivered products on par with a Fable-built one?** No. One of eight families is on par (notes-api), one slightly below (notes-api-js), six below. The gap is almost all outside what the hidden tests see: machine-made README sections (garbled in 5 of 15), silence in the brief turned into "not handled" (tracebacks in wordstats on a directory, an unvalidated shortlink code, csvsum turning `Milk, 3` into text), failing or zero-count unit suites shipped as delivered, test-rig and process residue in the product tree, no clean-up pass. The textkit-lib run 2 shipped a foreign `tasks_api/` web service and a `start.sh` launching it; textkit-lib run 1 is clean, so this is a harness accident.
2. **Are the agents working optimally?** Not on cost. Writing the product is 5% of model time; design and planning before code is 35% (architect 22.5%, mostly the revision after the design review); suite authoring 24%; fixes 16%. About half of every run is second passes. Roles returning little: scrum master (23 of 31 plans are one sprint), advice reviews (12 of 17 "not built: 0"), security review (one high finding in 21), tools-and-models.
3. **Where does most waste go?** Generation, not prompts: reasoning is about 51% of model time; 189 calls that reasoned to their budget took a third of all time; 217 replies reasoned over ~1,000 tokens and then only read (17%). The specification grows a 212-397-word brief to 10,800-27,300 words, and its revision costs more than its draft. Prompt-cache misses are second-order (at most 8% of wall time).
4. **Do tool calls need optimising?** The model is fine (18 of 1,799 failed, 17 correct refusals). The waste is what the harness returns: 150 ranged reads widened from 8,870 lines asked to 40,056 given; the decision log fetched 83 times because it is listed, not quoted; misleading tool text (`run_validation` says pytest is not installed); a suite author given no toolchain lines (77 discovery commands, virtualenv re-created 7 times).
5. **Do the tokens justify the product?** 80.0M input and 6.06M output tokens and 1,267 wall minutes bought 130/130 hidden tests, 99/99 quality tests and 221 criteria: 85 minutes and 5.3M input tokens a run for 48-777 lines of code. Justified for a beta of small services, commands and libraries; a lean pipeline is estimated at about 50 minutes (an estimate, not a result).
6. **Is the release criterion sound?** Weak. 24 of 24 only bounds the clean rate at 88% or better, and 3 of 3 per family at 37%. These families are a development set (755 ledger rows, about 2,150 fixes). Medium briefs, UI quality, change requests and four supported packs are not measured. The verdict layer failed more often than the product on 9711c68 (22 not-deliverable-but-all-passing in 70 rows against 2 real losses); 15fb1e8 has 0 in 16 but by point patches.

## Ranked plan (details and evidence in the angle reports)

Build now (general, product- and stack-agnostic; held until the count ends, then bundled):
- B1 Stop machine-written README sections at release (one written README plus verify-only checks); delivery notes in three sections; reviewer praise never recorded as open; repeated lines collapsed. (quality 1, 8; process 6)
- B2 Same brief gets the same pack; remove stray scaffold files at release; find how textkit-lib 2 took a setup of kind `http_api` past LF.2121 (reproduce with its stack record). (quality 2; process 2)
- B3 Gating findings and skipped or zero-count unit suites do not ship as `delivered`: the unit gate fails on uncollected test files and `--passWithNoTests` once test files exist. (quality 4, 7; process 7)
- B4 Start, port and data-directory criteria proven by the harness, not a model-written test; a library or CLI never runs `start.sh` as its own-start check (the cause of both start-script cuts). (process 4; waste B2)
- B5 Stop suite send-backs that are not the suite's: fix the "test's own code" classifier, turn a no-write visit that names a product file into a product defect, never resend an unchanged finding (47 min and one cut). (agents B1)
- B6 Bound read widening by characters and by what was asked; quote the decision log in early stage requests; give the suite author the toolchain lines; correct the `run_validation` text; drop `module_exports` from default lists. (agents B2, B3, B6, D1)
- B7 No sprint-plan call and no scrum coverage check when only one sprint is allowed. (waste B1; agents B7)
- B8 Contract lines rendered from structured fields; fix the opening-backtick-as-program bug (16 lines skipped in one run). (process 5)
- B9 Ledger gains first-pass/second-pass minutes, fix kind and outcome, reasoning minutes; `loop.sh state` generates the whole live table (STATE "Live now" is stale: names qwen3.6 and 967cdd0); every switch gets a firing signal and an expiry.
- B10 `FIT_CHECK_BLOCKS` on, or a typed confirmation, so a medium brief is not silently accepted.

Measure first (one arm each; quality-risk items last):
- M0 Zero model cost: replay each run's stage snapshots (`refs/harness/stages/...`) through the hidden scorer to see what the time after the first build added.
- `SPECIFICATION_SIZED_TO_THE_BRIEF` (built, zero runs); design revision as old/new edits not section rewrites; no revision unless a finding is held as product-breaking; contradiction-check precision on the 49 shipped findings (no model).
- Short reasoning budget on a visit's first reply while it has only looking tools (up to 11% of time); reasoning budgets per stage (largest saving, highest risk).
- "Next to the brief" hidden tests per family so silence-defaults can be measured (quality 3); `CONTESTED_TESTS_CONFIRMED`; session scope for agent conversations; one closing review for single-sprint products; a clean-up pass; a budget on unit-test and mutant fixing.

Drop: web tools offered to the model, `SPRINT_TIME_BUDGET`, `NEAR_GREEN_REPAIR_TO_ROUND`, `SUMMARISE_LATER_WITH_HEADROOM`, `QA_PROMPT_TRIMMED`, the release contract probe for commands and libraries, more prefix-cache machinery, more loop and re-read guards, per-switch 2+2 arms as the standing method, and further point fixes in the four fix-on-fix subsystems (README/stranger replay, dispute, contract probe, contradiction check) before a design review of each.

## Launch (12-15)

The process reviewer judges 12-15 defensible only as a beta limited to small Python and JavaScript services, commands and libraries, and only if a **held-out batch of 8 runs** passes 7 of 8 (expenses-api x2, reading-list x2, web-todo, notes-api-hono, two fresh prose briefs) and B3, B10 and the notes clean-up (B1) are in. Top launch risks: a brief unlike the benchmarks; a medium brief accepted; a false not-deliverable the user cannot check; a wrong-shaped product marked delivered (textkit-lib 2); the notes wall; page quality unmeasured (screenshot rubric empty in all 15 rows); queueing at 37-174 minutes a run on two slots; the 12-10 bundle resting on 2-3 runs per family; the operator login in tracked `docs/HANDOVER.md`.

## Decisions (delegated 12-10: taken by me, owner may overrule)

1. Count textkit-lib 2 (foreign files shipped, all hidden tests passed)? My recommendation: do not count it (count 15 of 24 now), because the count is meant to show clean delivery.
2. Add the held-out batch of 8 as the go/no-go for 12-15? My recommendation: yes, run it after the count, on 15fb1e8 plus only the B-items that are bug fixes.
3. Build B1-B10 now and deploy at the end of the count (a break of the freeze), or after launch? My recommendation: build now behind no switch where it is a bug fix (owner rule), deploy at the count's end.
