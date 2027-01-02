# web-todo-react, fourth run (Measure run 2, arm line 144), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
On: `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING`. Off: `UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE`. 14:57 to 16:33 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| web-todo-react, run-b15e5635 | 10/10 | 6/6 | 6/6 | 0.667 (0.917), 12 of 12 | delivered, honest | 97 min | 4 | 4 / 2 / 2 |

Earlier runs on this version: 10/10 three times, in 114, 86 and 120 minutes.

## What happened

- 15 of 17 locked tests passed at the first round, 15:56 JST. The production build failed there and was fixed by 16:02.
- **The dispute worked as meant.** Two tests no right product could pass were put to it at 16:04 and both were called wrong: one
  waited for a ticked box on an item that had just left the view, the other expected a state its steps never made. The
  repair changed those lines only, and the suite was 17 of 17 at 16:09. Two fixers had tried to change
  the product for them at 15:58 and 15:59 without making them pass.
- From the green suite to the release took 24 minutes: one send-back for specialist advice and for shorter code. The brief
  allows at most 500 lines: the product has 404 lines of TypeScript, and 562 with its stylesheets. No test counts them.

## Features to improve

- Say in the specification what a brief's line limit counts, and measure it once at release.
- Otherwise none new. This is the good case to compare M2.61 and M2.49 with: the dispute was asked early, quoted each step that cannot hold, and the
  repair was run before the next round.
