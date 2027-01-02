# splitbill-cli, fourth run (Measure run 2, arm line 142), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Both arms off; 14:07 to 15:39 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| splitbill-cli, run-34cfbc24 | 10/10 | 4/4 | 6/7 | 0.917 (0.917), 12 of 12 | delivered with known defects, honest | 92 min | 3 | 1 / 0 / 0 |

Earlier runs on this version: 10/10 three times, in 88, 51 and 81 minutes; capability 7/7, 7/7 and 6/7.

## What happened

- 9 of 10 locked tests passed at 15:02 JST. The one failing test was put to a dispute, called wrong and repaired; 10 of 10 at 15:17.
- **Capability lost:** a file whose first line is a comment is accepted, and the next line is read as the people line. The
  brief says it is an error when the first line isn't a people line. Run on the shipped product: balances and exit 0.
- **The specification worked the brief's own example out wrong** (ben +15.25 and cara -15.25, where it is -4.75 and -35.25).
  The locked tests have the right figures. The README copied the wrong ones, and the release was held for it at 15:23.
- After the hold the README's use and JSON examples are right, but its worked example now charges anna for a "hotel payment"
  that is not in the file, and prints `anna +45.00`; the tool prints +40.00. The milestone review saw this at 15:38 and
  recorded it as minor.
- **The release lists the repaired finding as still open.** The same milestone review says that it "is fixed" and accepts the
  sprint. The release also says twice that the product breaks its interface contract; both lines are the specification's wrong figures.

## Features to improve

- M2.57 (new): an example the product can run is checked by running it, in the README and in the contract.
- Item 13 of the 12-30 list, second case: a repaired finding quoted as open at release.
