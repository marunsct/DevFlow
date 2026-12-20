# web-todo-react, 2026-12-21

run-4b255c8e, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. **Mixed** (deploys into it). Finished 02:25 JST,
about 113 active minutes.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 10/10 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes; the locked suite noticed 10 of 12 deliberate changes, and all 12 with the
product's unit tests.

## What did not

- The design review left the specification contradicting itself (an environment variable, the rendering contract).
- A development-only dependency (`tinypool`) has a known critical advisory; it does not ship, and the delivery says so.
- Two fixes were reverted and three defects left open.

## Added value

A working React to-do page with a README and a CI file.
