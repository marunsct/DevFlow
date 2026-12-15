# Batch 3 review: the fresh frozen batch on harness 5bc040c6 (12-15, 09:49-20:20 JST)

Model `Qwen4 35B A3B GSQ-RCO` (IQ3_XXS), FRONTIER=false, two runs at a time, no deploys into the batch.
Fifteen scored runs; the harness carried the fix bundle LF.2204-2241 (contract gate, suite judged against the brief, dispute path, rigs).

## Results

| Run | Hidden | Quality | Verdict | Note |
|---|---|---|---|---|
| textkit-lib 4 | 8/8 | 7/7 | delivered | separator edge held (lost in an earlier run) |
| wordstats-cli 4 | 8/8 | 6/6 | delivered_with_known_defects | apostrophe edge held (lost in an earlier run) |
| openhours-lib 3 | 10/10 | 5/5 | delivered_with_known_defects | first scored 0/10: a rig miss, rescored after the rig was widened |
| csvsum-cli 21 | 9/9 | 6/6 | delivered_with_cuts | |
| shortlinks-api 5 | 8/8 | 4/4 | delivered | |
| pantry-api 7 | 10/10 | 6/6 | delivered | three remediation loops, converged |
| tasks-api 9 | 10/10 | 7/7 | delivered_with_cuts | two sprints |
| notes-api-go 14 | 9/9 | 8/8 | delivered_with_known_defects | |
| countdown-page 3 | 10/10 | 5/5 | delivered_with_known_defects | first clean score for the family (earlier "losses" were rig misreads) |
| expenses-api 3 | 10/10 | 6/6 | delivered | |
| dupes-cli 3 | 10/10 | 5/5 | not_deliverable | false block: final brief check |
| notes-api 5 | 9/9 | 8/8 | not_deliverable | false block: stranger replay |
| signups-api 3 | 10/10 | 6/6 | not_deliverable | false block: contract probe, service start |
| fullstack-reading-list 8 | 10/10 | 5/5 | not_deliverable | false block: contract probe, service start |
| hours-cli 8 | 6/9 | 5/6 | delivered_with_known_defects | real silent loss |

Ten delivered with full hidden marks and no false block; four had full hidden marks and were held; one lost hidden tests.
Fourteen of fifteen reached full hidden marks.

## What the bundle did

- The interface-contract rules (LF.2213-2216) held: none of the four false blocks came from them. In the earlier frozen batch the contract probe blocked correct products six times.
- The two brief edges that had cost tests before (textkit separator, wordstats apostrophe) held in this batch.
- The new suite-against-the-brief check (LF.2230) fired as a named open gap on countdown-page and textkit; it did not fire on hours-cli, where the loss was the specification's own rounding choice.

## What is still wrong (each filed or built)

1. Four new false blocks, three mechanisms, all deployed at 20:41 JST as bundles F and G (LF.2250-2252): the stranger replay ran a README file-layout row as the start command; the final brief check read "must never delete" as a missing delete feature; the contract probe counted its own time limit (exit 124) on a service start command as a broken contract (twice).
2. The specification invents a lossy numeric bound the brief never sets (hours-cli rounding to one decimal, openhours-lib's 8-day search window, a "most length" bound): a check is being built (LF.2253, behind a switch).
3. Real defects the hidden tests do not see: openhours-lib `next_opening` (8-day window), a leftover placeholder package from another product in the openhours-lib delivery, a directory-sync failure rolling back memory in notes-api-go.
4. Rig misses still happen on first contact with a held-out family (openhours-lib this batch); five rigs were widened this day.

## Compared with how other harnesses work, and what to add

Not re-surveyed this batch. The ratio of false holds (4 of 15) now exceeds the ratio of real losses (1 of 15): the release is stricter than the product's actual quality. After this deploy the next measure is whether false blocks reach zero on the same four families.

## Next

Fresh frozen batch on the deployed harness (064d6e65) once LF.2253 is built and deployed: dupes-cli, notes-api, signups-api, fullstack-reading-list, hours-cli first, then new first-contact briefs.
