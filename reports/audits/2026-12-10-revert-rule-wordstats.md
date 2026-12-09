# Did the revert rule keep a correct fix out? (wordstats-cli, 2026-12-09)

Run `run-ec52489d-4bf8-412c-8eac-9b65088f9062` (wordstats-cli, harness `a179fc10`, qwen4-35b-a3b),
cancelled after 3 h 29 min in sprint 1, attempt 4. Times are JST. Conclusion: **no change to the revert
rule** (fix-log LF.2145). The rule was right on every measurement it was given. The fault was in the
locked suite, and in the suite repairs that kept it.

## What happened

The product's `WORD_PATTERN = re.compile(r"[^\W_']+")` drops the apostrophe, so "It's" counts as two
words. The pattern did not start with a fixer. The specification (principal_architect, 18:16) set this
exact regex. It also stated the right rule ("letters, digits and apostrophes") and gave an example,
`findall("It's x-y 42") == ["It's", ...]`, that the regex contradicts. The acceptance author copied the
regex into the suite's oracle.

**(a) Why a fix that changed only the regex broke the stdin tests.** `test_ac4_reads_standard_input` and
`test_ac6_runs_as_a_module_from_the_project_directory` worked out their expected word count with the same
wrong regex:

- in lock v1 (18:53), through the suite's shared `expect()` helper (`WORD = re.compile(r"[^\W_']+")`);
- in lock v2 (21:01), through an inline `re.findall(r"[^\W_']+", text)`.

The QA repair at 20:25 wrote that inline copy into both tests, with a comment saying "It's" is one word.
The repair at 20:53 corrected the shared helper but not the inline copies. So both tests passed only
while the product had the same fault.

The cause was none of these:
- **the fixer's other edits.** The fix that changed only the regex broke the same two tests.
- **the added regression tests.** `tests/test_word_pattern_regression.py` is a unit test, and the
  acceptance suite runs the product as a subprocess.
- **test order or stale state.** Each test writes its own files under `tmp_path`.

Only the first revert (18:58) also broke `test_ac4_ac8_top_reads_standard_input`. That one came from the
fixer's other edits.

I reproduced it on a copy of the workspace, with both locked versions and the product as it ended, regex
as shipped versus `(?:[^\W_]|')+`:

| lock | product as shipped | regex corrected | change in passing tests |
|---|---|---|---|
| v1 (18:53-21:01) | 23/26 (ac1, ac3, ac7 fail) | 22/26 (ac1, ac7, ac4, ac6 fail) | +1 (ac3), -2 (ac4, ac6): a net loss |
| v2 (21:01-end) | 23/26 (ac1, ac3, ac7 fail) | 24/26 (ac4, ac6 fail) | +3, -2 |

No product passes either version. In v1, ac1 and ac7 asserted both the helper's count and a hand count
that disagreed with it.

**(b) Did the rule keep a correct fix out?** Mechanically, yes: the regex fix was right by the brief,
and every revert removed it. But the rule could not have known that from what it measured:

- **Under v1**, the corrected regex lost more locked tests than it gained. No net-gain rule keeps that.
  Seven of the nine reverts happened under v1.
- **Under v2**, the trade was +3 locked tests for -2 locked tests. `KEEP_NET_GAINS` (on) asks for at
  least 4 locked tests gained and 3 times the number lost. The two reverts under v2 were at 21:07 and 21:27.
- **Telling the cases apart takes reading the tests.** "A fix gains locked tests A and loses locked
  tests B" measures the same for a right fix against a suite that contradicts itself as for a partial
  fix that breaks a right criterion. No count separates the two. A rule like "keep it when the broken
  tests depend on the same defect" cannot be computed without that reading, and reading the tests is
  the dispute's job.

The harness did route the contradiction to the dispute, three times:

1. **DR-13 (19:16).** It was held because a fixer reported the contradiction in its blockers. It was
   shown only the tests that kept failing, and called none of them wrong.
2. **DR-14 (19:54).** It was held after two reverts for the same locked test. It was shown ac4 and ac6,
   misread their computed expectation as 5 words, and ruled them right.
3. **DR-15 (20:25).** It called all four tests wrong and reopened two of them; the other two were past
   the cap. The QA repair then wrote the same wrong regex back in, and the review locked v2 with it.

## Measured against the rule's record

All 1,102 transcripts were read in the worker without being changed:

- 156 runs had a fix reverted for breaking a locked acceptance test: 436 reverts in all.
- In only 3 of those runs did any dispute ever rule one of those tests wrong: 21 reverts, 9 of them in
  this run.

A dispute can miss a wrong test, as DR-14 did, so this is a lower bound. Even so, in 153 of 156 runs no
dispute ever ruled wrong a locked test that had reverted a fix. The locked-for-locked bar was set on
measured cases in both directions (`net_gain.py`: LF.1447, and the "5 gained, 1 criterion lost" case).
LF.1547, LF.1706 and LF.2091 change what a fixer is told after a revert, not whether the fix is kept.
From the first revert on, fixers' requests carried what the reverts broke and the instruction to keep
those tests passing (19:16, 19:37, 20:16, 21:01, 21:17). One fixer
(19:13) correctly said the suite could not pass, which is what that path is for. Loosening the bar for
two reverts in one run, which could not have delivered anyway, is not supported.

## Found on the way (not the revert rule; for filing)

1. **A suite repair carried the same fault forward.** The tests that DR-15 called wrong were rewritten
   with the exact code it had quoted as the fault (`[^\W_']+`). The repairer checked its work by "23
   passed / 3 failed, the same as before" against a product that has the same fault, a check that cannot
   fail. A general check worth considering: after a repair, the code a ruling quotes as the fault should
   no longer appear in a repaired test. This is close to leg 1 of `contested_tests` (off).
2. **The specification's own code contradicted its own example.** The spec gave the regex
   `[^\W_']+` beside the example `findall("It's x-y 42") == ["It's", ...]`. Running the spec's own
   examples through its own code would have caught this before the suite was written.
3. **The defect closed at 21:30 was closed by a test file that rewrote the product's pattern.** The
   fixer wrote `tests/test_word_pattern_regression.py` with
   `wordstats.cli.WORD_PATTERN = WORD_PATTERN` at import time. The whole unit session then ran against
   a corrected pattern while `wordstats/cli.py` kept the wrong one. All 80 unit tests pass on the shipped
   product, and the ledger says "fixed ... changed tests/test_word_pattern_regression.py". A test file that
   assigns into the product's module is a fix the fix guard should not accept.
4. **The empty-stdout unit failures (24 of them) were a fault in the product's own tests, not the
   product.** In `tests/test_main.py`, the `capture` fixture patched `sys.stdout` when the fixture was
   set up. pytest's capture sets `sys.stdout` again when the test body starts, so the buffer stayed
   empty. I confirmed this with a probe, and a fixer found the same at 19:13; it is fixed in the final
   `test_main.py` by using `capsys`. Guidance for this belongs in the python-cli pack, if anywhere.

## What could not be established

- How many tests each reverted fix gained. The ledger keeps only what a fix broke; the gain is in the
  worker log line. The counts above come from my reproduction, not from the run's own measurements.
- Whether the hidden tests would have scored the corrected regex higher. The run was cancelled before
  scoring.
- Whether the 3 runs out of 156 share one shape. Only this run's was read.
