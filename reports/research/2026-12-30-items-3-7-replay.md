# Items 3 and 7, offline replay over the frozen week (2026-12-30)

**Summary.**

- **Item 3 passes its gate, narrowly, on its final version.** It works each expected value out blind before the
  lock.
  - It flags all three wrong values.
  - It falsely flags 5 of 53 clean suites.
  - It also caught 7 wrong first locks in clean runs, each repaired later in its run.
  - Three faults found by the first pass (10 of 53 false) were fixed before the second pass. Because of that, the
    next Fix batch should confirm the result on runs the check has not seen.
- **Item 7 fails its gate on both halves.** It holds an open point to the brief.
  - It holds the re-sign-up refusal, but the rounding rule in only 1 of 5 runs.
  - It holds 10 of 11 clean specifications.
- Both switches stay off.

What was replayed: the model halves of items 3 and 7 of
`reports/reviews/2026-12-30-fable-frozen-week-review.md` (section 6). Each is built behind its own switch, which is
off by default:

- Item 3: `EXPECTED_VALUES_WORKED_OUT_BLIND`, `src/app/acceptance/expected_values_blind.py`, LF.2449.
- Item 7: `OPEN_POINTS_HELD_TO_THE_BRIEF`, `src/app/graph/open_points.py`, LF.2451.

How it was replayed: `scripts/bench/items_3_7_replay.py` (LF.2450).

- Each run's stored first lock, specification and decisions were read from the worker, read-only.
- The local model the runs use answered, with at most 2 requests at once, while six live runs shared the server.
- No hosted model was used.
- Every reply is kept by its request in `/tmp/claude-1000/s/287417583506/scratchpad/items37/cache`. A pass can be
  repeated without the model, until the scratchpad is cleared.

The clean set is the frozen week's 54 runs that passed every hidden test.

Results below were judged by reading the evidence for each flag:

- **True:** the first lock really held a value the brief's own rule does not give. In every case it was later
  repaired by a second lock, or the brief's rule plainly says so.
- **False:** the value worked out, or the statement held, is not against the brief.

## Item 3: expected values worked out blind before the lock

### Losers: the three wrong values the gate names

Final version (commit e2d668e6). The table below is from the last pass; e145bfc0 gave the same three.

| Family | Test line | Locked value | Worked out | Verdict |
|---|---|---|---|---|
| numerals-lib | `test_ac2_reverse_conversion.py:26` (`mMcMxCiV`) | 1994 | 2994 | true |
| splitbill-cli | `cli.test.js:235` (payer not among the sharers) | anna −30, ben −30 | anna −45, ben −45 | true |
| signups-api | `test_persistence.py:62` and `:67` (a freed place) | free places 1 | 0 | true |
| signups-api | `test_persistence.py:37` (who takes the freed place; found in the last pass) | "Bo AC9" | "Cal AC9" | true |

All three are flagged.

The versions before it missed numerals-lib and splitbill-cli some of the time, for four reasons:

- the model misread `mMcMxCiV`;
- it copied a value from a comment;
- it wrote null where the brief gives no format;
- the second reading rejected the true 2994 until it was shown the first reading's working.

Each of these was fixed in general (the fix-log row LF.2449 lists the fixes).

### Clean runs

53 of the 54 clean runs could be read (one has no stored first lock). They were replayed twice.

**First pass (commit e145bfc0).** 17 suites were flagged: 7 true, 10 false.

Five of the false flags came from three faults of the harness's own, now fixed. Each fix is general and has a test
that fails on the old code (commits c995da78 and e2d668e6):

- **A list of accepted answers was read as one answer.** `expect([204, 404]).toContain(status)` was worked out as
  `[204]`, in 2 suites. Names a loop asserts absent were read as output. Fix: a list that a membership check
  accepts, and any value on a line that checks absence, is no longer blanked.
- **A value written as a sum was compared as text.** `2 + 3` against 5, and `"X" + "IV"` against "XIV", in 2
  suites. Fix: an expression of plain values is now compared as its value.
- **A key was blanked with its value.** The mark `"status": "waiting",` was blanked whole and then worked out as the
  record's name, in 1 suite. Fix: only the value is blanked now.

**Second pass (commit e2d668e6, the final version).** Mostly answered from the cache: only the files whose blanked
text changed were asked again.

| | Suites | Lines |
|---|---|---|
| Clean suites flagged | 12 of 53 | |
| True (first lock wrong) | 7 | 14 |
| False | 5 | 10 |

The true flags. Each of these runs locked a wrong value first and repaired it in a later lock. The check would have
caught it before the lock:

| Family | Locked | Worked out from the brief |
|---|---|---|
| wordstats-cli | top words "a", "b" for "bB bB aA aA zz" | "aa", "bb" (the brief compares words in lower case) |
| notes-api-java | 1 note still found by its old title after the update replaced it | 0 |
| dupes-cli | 1 group at a threshold the pair is not smaller than | 2 |
| league-api | away side won 1, lost 1, 4 points, after losing 3-1 and 1-0 and drawing | won 0, lost 2, 1 point |
| splitbill-cli | eli and fay at 0 after dana's 60 shared by all three | −20 each |
| web-todo | counts for a second task the test never adds | one task's counts |
| signups-api | 1 free place after three sign-ups to three places | 0 |

The false flags:

| Family | What went wrong |
|---|---|
| web-todo-react | a count after two toggles. Worked out as 2; the test expects 1 and passed against a product that passed every hidden test, so it is counted false. |
| recipescale-cli | lines that pass through unchanged. The marker took a line of a joined string, and the second reading misread "1 1/2" |
| wordstats-cli | a line count read as a word count |
| numerals-lib | a module-level table the test builds, marked as expected results |
| signups-api | the promoted person's "position", which the brief leaves open, read one way |

The splitbill-cli true suite also carries 2 false lines (a person outside the list worked out as owing a share).

### Gate

**Item 3 passes its gate on the final version, narrowly.**

- **Recall.** It flags the three wrong values (numerals-lib, splitbill-cli, signups-api).
- **False flags.** It falsely flags 5 clean suites in 53, 9.4%, against a limit of fewer than 1 in 10.

Two cautions:

- The three fixes between the passes were found on these same 53 runs. The second pass is therefore not a fresh
  measurement, and the first pass (10 of 53 false) failed.
- The check also caught 7 wrong first locks in runs that went on to pass. Those repairs happened later in the run,
  at a cost.

Recommendation:

- Keep `EXPECTED_VALUES_WORKED_OUT_BLIND` off in this Measure run.
- Switch it on as an arm in the next Fix batch. Pass there is the same gate, on runs it has not seen.
- The remaining false flags are model misreadings (a count, a mixed number, a table) that the second reading did not
  catch. They are not harness faults.

Cost: one call marks a test file, a second (reasoned) call works its blanks out, and a third settles any
difference.

## Item 7: an open point the specification may not decide beyond the brief

### Losers

The final version is commit a7d7a1ae. It adds one line to the prompt, which tells the model to work the brief's own
rule out on the statement's example, and it holds a quote that a reply repeats only once.

Eleven runs were replayed. Nine of them lost a hidden test; two (a signups-api run and a splitbill-cli run) passed
every hidden test and were in the list by mistake, so their results are counted with the clean runs below.

| Runs (family) | What they lost | Held | Verdict |
|---|---|---|---|
| 2 signups-api runs that refuse a second sign-up after cancelling | the re-sign-up test | 2 of 2. The refusal (409 for a person who cancelled) is quoted from the criterion, the data contract and the unique key | true |
| 1 signups-api run that deletes a cancelled row | a free-places count | held: "409 when the person already holds a place" (the brief's own rule), "exactly one place is freed", "no route to delete a workshop" | false. Nothing it holds goes beyond the brief, and the loss is not about an open point |
| 5 splitbill-cli runs | the uneven-share rounding test | the rounding rule held in 1 of 5 (the odd cents handed to the first names, held under the point on the text output) | 1 true, 4 missed |
| 2 of those 5 splitbill-cli runs, as well | | "an empty list after `\|` is a line-numbered error", "comments may not precede the people line" | additions on a point the intake asked about, but not what lost the test |
| 1 splitbill-cli run whose payer is wrongly charged | a sharing test | nothing | right: its specification decides no open point beyond the brief |

Why the rounding rule was missed in 4 of the 5 runs:

- In 3 of the 4 runs the rule is the remainder one ("the first `amountCents % n` names get one extra cent"), and the
  intake asked how balances are rounded. Even shown the rule's own example (10.00 split three ways giving 3.34 /
  3.33 / 3.33), the model answered that nothing goes beyond the brief. It reads handing out the odd cents as
  settling how to round, not as changing a share the brief calls equal.
- In the fourth run each amount is rounded on its own (`Math.round`). Its rounding statement was not held, though
  other statements on its open points were.

### Clean runs

The pass was stopped after 9 of the 54 clean runs, because the outcome was already decided. The two clean runs that
were in the loser list were held as well: the signups-api run for "refuse a duplicate workshop name", and the
splitbill-cli run for its rounding of each share, a rule its hidden tests accept.

| Run (family) | Held | Example of a statement held |
|---|---|---|
| notes-api-php | yes | "Answers 200 with a JSON array of every note, ordered by ascending `id`" |
| wordstats-cli | yes | the argument-parser's usage error, exit 2 |
| hours-cli | no | |
| accesslog-cli | yes | "under `--json` this is the only thing written to stdout" |
| notes-api-change | yes | "a whitespace-only tag is refused with 422" |
| openhours-lib | yes | "every invalid schedule raises `ScheduleError`, a `ValueError` subclass" |
| notes-api-go | yes | "`Note.ID` is an integer, positive and unique", "refuse empty body" |
| web-todo-react | yes | (choices on the order and form of the list) |
| notes-api-hono | yes | (choices on the identifier and the refusals of a bad body) |

8 of these 9 clean specifications were held, and 10 of 11 counting the two clean runs above. Every one of these
holds is false.

- Each is a choice the specification has to make on an open point: an order, an error class, a refusal of input
  that is plainly bad.
- None of them changed a hidden test's outcome; all nine runs passed every hidden test.

### Gate

**Item 7 fails its gate on both halves. It stays built and off.**

- **Recall.** It holds the re-sign-up refusal (2 of 2). It holds the rounding rule in only 1 of the 5 runs that lost
  for it.
- **False holds.** It held 10 of 11 clean specifications. The gate allows fewer than 1 in 10.

Why it fails:

- Nearly every intake answer is recorded as "nothing added", so nearly every specification has to decide something
  on an open point. The intake asks about exactly the points a specification must settle.
- A refusal or a rule on that point is usually the right engineering choice. The model cannot tell the harmless ones
  (refuse an empty list, order by id) from the one that loses a hidden test (refuse a second sign-up).
- Telling the model that any refusal on an open point is an addition bought recall on signups-api. It cost
  precision everywhere else.
- An earlier version required a quote of the brief sentence that the statement goes against. It held nothing on
  signups-api, so it was reverted.

What might work instead: hold only what the brief's own words contradict, not everything that goes beyond them.
That is a different check. It would need the brief to state the rule, and on signups-api it does not ("can't sign
up twice" does not say whether a cancelled sign-up counts). For the record, the always-on half of item 7 (a held
finding is resolved only when the overruled statement has left what the builders read) is not built here.

## Shared notes

- Speed: the server's slots were taken by the six live runs. One run's item 3 reading took about 1.5 to 18 minutes;
  one open point took about 80 seconds, longer when a reply repeated one quote until it ran out of tokens.
- The replay script's cache stores the first 4,000 characters of each request with its reply.
