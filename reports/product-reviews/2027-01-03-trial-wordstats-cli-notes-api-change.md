# wordstats-cli and notes-api-change, trial runs on the order of work, 2027-01-03

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Both started on 8e2ff8c3 and resumed on b26e831f at 23:38 JST (mixed versions): a check of
the new code, not a measurement.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| wordstats-cli, run-c6018e58 | 8/8 | 6/6 | 6/6 | 0.4 (1.0), 5 of 5, thin | delivered, honest | 72 min | 6 | 2 / 0 / 3 |
| notes-api-change, run-f3c8ae32 | 14/14 | 8/8 | - | 0.583 (0.667), 12 of 12 | delivered, honest | 79 min | 2 | 2 / 1 / 1 |

## Whether the new fixes acted

- **One fix for a failing unit test (LF.2588), wordstats-cli: acted, and was right.** Five unit tests expected `apple 1` for a text with "apple"
  twice. The sprint had ended on them after three attempts. At release one fix corrected the tests, left the product alone and said so in the
  release. The edit and its reasons were read against the brief: correct. Without it the verdict would have been "delivered with known defects".
- **Findings tied to the product they were read on (LF.2586):** nine were kept on notes-api-change and one on wordstats-cli. None was printed
  as "said earlier": none had been carried into the release from changed code.
- Both verdicts are plain "delivered" on fully right products.
- Empty intake answers: the two left on notes-api-change say what was decided, then "nothing added"; they are in the full list only.

## Found in the products, and seen by no test

1. **wordstats-cli: the README holds the whole document twice**, with the model's own words between the copies ("Wait — I introduced a typo ...
   Fix it."). Its reply was saved whole. The only one of 1,674 stored products. Being fixed (LF.2608).
2. **wordstats-cli: a word loses a leading apostrophe.** The brief calls a word "a run of letters, digits and apostrophes"; `'tis` is listed as `tis`.
   The specification gave a pattern without apostrophes at all, the builder repaired it only inside and at the end of a word. Neither the
   locked suite, the hidden tests nor the quality tests try one at the start.
3. **wordstats-cli: `characters` is 4 for a file of 6 characters with Windows line ends**, because the file is opened with line ends translated.
   The brief: "counts every character, newlines included". No test tries it.
4. **notes-api-change: `GET /notes/²` answers 500.** `isdigit()` accepts characters `int()` refuses. The security review saw it, with this very example,
   and rated it low; it stands in the product's review documents, not in the release. The handler hides the details, so nothing leaks.

## Features to improve

- A review finding that names an input and a wrong answer (4) can be tried instead of rated: if the product does answer 500, it is a defect with
  a proof. Filed (plan, "Filed from the trial runs").
- The specification's own pattern contradicted the brief's definition (2), and three parties repaired around it. Same entry: an exact value the
  specification gives for a term the brief defines is checked against the brief's words.
- The quality tests of wordstats-cli need a leading apostrophe and Windows line ends. Added after the next Measure run is frozen or before it starts,
  never during it, since scores before and after are not compared.
- notes-api-change: handoff 0.875, no CI file, because the product it changed has none. Known; not counted against the change.
