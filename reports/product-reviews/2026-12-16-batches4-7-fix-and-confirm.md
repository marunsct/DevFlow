# Batches 4 to 7: fix and confirm (12-15 20:41 JST to 12-16 10:00 JST)

Model `Qwen4 35B A3B GSQ-RCO` (IQ3_XXS), FRONTIER=false, two runs at a time. Four harness versions, each frozen while its
runs were live: 064d6e65 (batch 4), 7b9da316 (batch 5), 76558c23 (batch 6), 3b3028ad (batch 7). Batch 3 (5bc040c6) ended
with four families falsely held at release and one real silent loss; these batches built one fix per cause and re-ran those
families first.

## What was fixed, and the run that showed it

| Fix | Cause | Evidence it held |
|---|---|---|
| LF.2250-2252 | a README file-layout row read as the start line; a line forbidding an action read as a missing feature; a service start ended by the probe's own time limit | notes-api 7, signups-api 6 delivered |
| LF.2253 | the specification invented a lossy numeric bound (rounding, a search window) the brief never states | hours-cli 9 and 10 both 9/9 (hours-cli 8: 6/9) |
| LF.2254 | a contract line needing a folder only the tests build was called broken | dupes-cli 5 delivered (3 and 4 were held) |
| LF.2255 | a service shipped with no `start.sh` | signups-api 6 delivered; signups-api 5 showed the fix firing |
| LF.2256 | a test-runner line asking "exit 1 when any test fails" ran on passing tests and was called broken | signups-api 6 delivered |
| LF.2257 | a specification example changed what the brief keeps "exactly as it was" (built after textkit-lib 5; not yet deployed) | to be measured |

## Results since the fixes

| Run | Hidden | Quality | Verdict |
|---|---|---|---|
| dupes-cli 5 | 10/10 | 5/5 | delivered_with_cuts |
| hours-cli 9 | 9/9 | 6/6 | delivered_with_known_defects |
| hours-cli 10 | 9/9 | 6/6 | delivered |
| notes-api 7 | 9/9 | 8/8 | delivered_with_cuts |
| notes-api-go 15 | 9/9 | 8/8 | delivered |
| signups-api 5 | 10/10 | 6/6 | not_deliverable (false block, LF.2256) |
| signups-api 6 | 10/10 | 6/6 | delivered |
| fullstack-reading-list 10 | 10/10 | 5/5 | delivered_with_cuts |
| openhours-lib 4 | 10/10 | 5/5 | delivered_with_known_defects |
| csvsum-cli 22 | 9/9 | 6/6 | delivered |
| expenses-api 4 | 10/10 | 6/6 | delivered_with_known_defects (handoff 0.875) |
| wordstats-cli 5 | 8/8 | 6/6 | delivered |
| textkit-lib 5 | 8/8 | 6/7 | delivered_with_known_defects, silent loss (LF.2257) |
| pantry-api 8 | 10/10 | 6/6 | delivered_with_cuts (first scored 7/10: rig miss, widened) |
| tasks-api 10 | 10/10 | 7/7 | delivered |

Failed: fullstack-reading-list 9 (no structured answer from the acceptance author after three fresh retries; run 10 of
the same family passed that stage).

## What it shows

- **False holds went from 4 of 15 (Batch 3) to 1 of 15 here**, and that one (signups-api 5) was a new cause fixed at once.
  All four families held in Batch 3 have since delivered clean.
- **Every false hold so far was a harness probe judging a right product**; none hid a product loss. The remaining fix path is
  narrow lines (one cause per run), so expect a long tail of one-off causes rather than one large one.
- **Two real losses in these batches, both specification-invented departures from the brief** (hours-cli 8 before, textkit-lib
  5 here): the specification set a number or an example the brief did not, and the suite copied it. LF.2253 and LF.2257 are
  the same defence for two kinds of invention; a third kind is likely. The design review is the right place, and it is a
  prompt check: only measured runs show whether it holds.
- **Scoring rigs caused two false scores** (openhours-lib 3, pantry-api 8; signups-api 4 earlier): a rig that tries a few change
  routes must try the shortest legal one. Each rig fix is now tested against a product with only that route.
- **A failed run was missed for 25 minutes** because audits read the stage order only; audits now read `loop.sh status` first.

## Filed, not built

The HTTP and page contract lines (the largest group of the remaining blocks); an acceptance author that answers in prose after
its files are written; the openhours `next_opening` window and a forward walk with no backstop; a README that does not say
how to test (handoff 0.875 once); a .NET stack-trace gap; Java `read_docs` Maven names.

## Next

Deploy LF.2257 at the next gap with no run live, then a fresh frozen batch (batch 8) over the families that carry a
brief with an "exactly as it was" sentence (textkit-lib, wordstats-cli, csvsum-cli) and the families that were falsely held,
to see whether false holds stay at zero and whether the specification stops departing from the brief.
