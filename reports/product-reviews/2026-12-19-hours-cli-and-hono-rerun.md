# hours-cli and the notes-api-hono rerun, 2026-12-19

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, deployed 0aedd58c. Both clean, 09:41 JST start, six runs sharing the
model server.

| Run | Brief | Hidden tests | Quality tests | Verdict | Handoff | Silent loss |
|---|---|---|---|---|---|---|
| run-cc964805 (11:34) | hours-cli | 9/9 | 6/6 | delivered with cuts | 1.0 | none |
| run-4666f1e5 (11:27) | notes-api-hono | 9/9 | 8/8 | delivered | 1.0 | none |

## What to improve

1. **hours-cli:** one locked test (`--client` counts only that client) was reclassified under dispute, and three "the
   specification says opposite things" findings were left open in the verdict of a small command-line tool.
2. **notes-api-hono:** one piece of adopted security advice was never built (SR-2), and one deliberate change to
   `src/store.ts` went unnoticed by the locked suite.

## Note

The hono rerun picked the Hono starter, whose stack already names the runner the suite uses, so it did not exercise the
fix for this morning's failure (LF.2289).
