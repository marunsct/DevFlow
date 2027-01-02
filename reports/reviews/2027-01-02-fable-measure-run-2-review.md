# Deep review of Measure run 2: what it showed and what to do next

2027-01-02. This joins five reports by Fable reviewers, each on one angle: `2027-01-02-fable-measure-run-2-verdicts.md`, `-time.md`, `-tests.md`,
`-medium.md` and `-batch.md`, beside this file. They read the 156 small runs and the medium runs of one version (5c8656ca).
I checked the figures marked (checked) myself, from the run records; the rest are the reviewers'.

## The answer

**The harness builds the right product and then does not know it.** 151 of 156 small runs passed every hidden test, and every
whole medium run did. What is left to gain is mostly in what happens after the product is right:

1. **More than a quarter of all time comes after success.** 141 runs reached a fully green locked suite; 4,737 minutes, 27% of the total,
   came after that moment (checked). A direct release takes about 5 minutes. Most runs were planned again on review remarks or
   held, and they passed the hidden tests no more often than the runs that went straight on.
2. **Half the runs lock at least one wrong test, and the product is blamed first.** Of 301 locked tests sent to a dispute, 184 were
   ruled wrong, in 77 runs (checked: 184 rulings). The first such ruling came a median of 22 minutes after the first test run.
3. **The verdict repeats old news.** Of the 72 right products not called plainly "delivered", about 41 were marked down only by a statement
   that was out of date or never true, about 19 by a trivial one, and 7 had a real fault.
4. **Chains fail on a rule, not on the idea.** A part had to earn a customer's verdict before the next could start. Whole builds are better at today's
   sizes (9 of 9 with every hidden test, against no finished chain in 6), but they will meet their time limit at about twice the size.

One cause runs through all four. **The harness treats every remark as equal to a measurement.** A reviewer's reading, a locked test nobody could check, and a
sentence written an hour ago each have the power to hold, replan or downgrade a product that passes what was measured.

## What was done tonight

- The Fix batch went live at 22:24 JST. The reviewer of its code found five faults that matter; I have fixed them, each with a test
  that fails on the old code (LF.2565 to LF.2569).
- The reviewer's main lesson was that new checks should be run over stored products before they ship. I did that for all 51 cross-file
  checks, old version against new, on 185 stored products: with the fixes, the only new finding is a real fault. The new type
  check was replayed on the 14 typed products and would raise no defect on any of them.

## Order of work

### First: see that the Fix batch does what it should

About eight trial runs, chosen for what the batch changed: both change-request briefs, pantry-api, a page product, a command line program, two other
services and medium-2. The signs to look for are in `docs/improvement-plan.md`.

### Second: build these, each independent of the others

| # | Change | Why | Always on, or measured first |
|---|---|---|---|
| 1 | **A green product goes to release in one pass.** A review finding goes to one fixer, limited to the files it names, and is undone if the suite turns red. The sprint is planned again only if a locked test fails or the product does not start | 27% of time; the largest item, and not in the batch | measured first |
| 2 | **A failing locked test is judged before any fixer is sent**, at the first test run after a build. One that fails in its own code goes straight back to its author | wrong tests in half the runs; judging is 1.3% of model time | measured first |
| 3 | **Every sentence of the release record carries the version of the product it was seen on.** If its files changed since, it is checked again, or listed as "said earlier, not checked again", where it cannot change the verdict | about 26 of the 72 wrong verdicts; replaces five separate fixes | always on |
| 4 | **A unit test that still fails on the finished product gets one fix, and is named first if it still fails** | 5 of 9 such runs had a real fault, against 11 of 144 others (small numbers) | always on |
| 5 | **A chain goes on when the part starts, and the tests of what it hands on and of earlier parts pass.** One retry for a failed part; full verdict only on the last | would have let four of seven stops go on | always on, for chained runs only |
| 6 | **The specification is revised by edits, and only for findings that would break the product** | written twice in 147 of 156 runs; about 8% of model work | measured first |
| 7 | **Suite review stops when a round settles nothing** | 129 suites were locked with remarks still open; about 5% | measured first |
| 8 | **A command that replays any check over stored products**, required before a new check ships | would have caught the false finding tonight | tool |
| 9 | **Cached tokens on the run card** | the owner asked for it on 12-26 | always on |

### Third: measure once, in two groups

With about 150 runs, seven separate switches cannot each be judged: this run could not separate an effect of even ten minutes. So cross two groups on the
39 briefs, four runs each, as before:

- **Judging:** item 2, with three switches already built: `REVIEW_FINDINGS_JUDGED_BY_THEIR_CHECKS`, `EXPECTED_VALUES_WORKED_OUT_BLIND` and
  `UNIT_TESTS_JUDGED_AGAINST_THE_BRIEF`.
- **One pass:** items 1, 6 and 7.

Keep a group only if hidden and quality marks hold (151 of 156 runs, 980 of 996 checks here). Judge it on the share of right products called "delivered" (77 of
149 here) and on model time at the speed of one call alone, because elapsed time depends on how many runs share the server.

### Later: prove chaining at a size that needs it

After item 5, run a new brief of about 55 to 65 criteria, twice whole and twice chained. The two medium briefs are too small to show a gain.

## What to remove or stop

- **The two-rounds stop.** It saved no time, and it ended pantry-api before a new plan. Remove the switch and its code.
- **`OPEN_POINTS_HELD_TO_THE_BRIEF`.** It failed its replay. Remove it.
- **Strengthening locked suites to catch more deliberate changes.** That share is mostly set by the brief (73% of its spread), and it did not predict a loss. Report the
  figure with the unit tests (median 0.83).
- **One new check for each incident.** 25 of the 38 mechanical suite checks that fired did so in three runs or fewer.
- **Printing remarks that say nothing is wrong.** 1,214 of 2,130 sentences in the release records are of two kinds that rarely inform.

## What is not certain

- Nobody scored the products at the moment they first went green. Item 1 rests on their later marks, which is why it must be measured.
- The reviewer expects the Fix batch to raise "delivered" from 77 to about 105 to 110 of 149. That is an estimate from reading the code.
- The 22 minutes before a wrong test is found also hold real fixes, so not all of it would be saved.
- What the later suite reviews and the second writing of the specification prevent is unknown, because every run had them.
- A ruling on one locked test also covers a test of the same title in another file. None of the 125 stored rulings names a file, so this could not be settled.
