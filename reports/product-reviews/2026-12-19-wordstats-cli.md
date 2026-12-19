# wordstats-cli, 2026-12-19

run-bd68b115, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, deployed 0aedd58c. Clean (one harness version).
09:41 to 10:51 JST, with five other runs sharing the model server.

| Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|
| 8/8 | 6/6 | delivered | 1.0 | none |

The last wordstats run lost one hidden test silently (`don't` counted as two words). This one counts it as one.

## What worked

A locked test expected 4 words for `don't 2024 well`, because its own pattern split the apostrophe. The dispute step
named the test as wrong, QA rewrote it, and the product satisfies the rewritten test. A wrong test was not allowed to
push the product into a wrong behaviour.

## What to improve

1. **The entry point and the command function disagreed** (one passed parsed arguments, the other parsed them again),
   so every command crashed after the build: 2 of 26 tests passed until a fix round. Two builders wrote the two files
   and nothing ran the program between them.
2. **Four "the specification says opposite things" findings were left open** in the verdict of a small command-line
   tool. They are about the document, not the product, and they bury anything the owner should read.

## Added value

A working CLI with a README, a CI file and 26 passing tests.
