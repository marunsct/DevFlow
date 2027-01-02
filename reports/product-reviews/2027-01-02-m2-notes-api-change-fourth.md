# notes-api-change, fourth run (Measure run 2, arm line 148), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), not paused.
Both arms off; 16:09 to 19:56 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-change, run-85fac69e | **13/14** | **7/8** | none for this brief | 0.5 (0.5), 12 of 12 | delivered with known defects, **silent loss** | 227 min | 7 | 13 / 1 / 6 |

Earlier runs on this version: 14/14 and 8/8 three times, in 80, 71 and 304 minutes.

## What happened

- **Deleting a note breaks the connection.** The product answers 204 with a stated length of 0 and then a body of `{}`. The
  server fails on the extra body ("Too much data for declared Content-Length") and closes the connection. Reproduced with the same few
  lines on their own: a client that opens a connection for each request sees only the 204; one that keeps its connection
  open gets "connection reset" on its next request. Most programs and proxies keep it open.
- The code carries a long comment on why this form was chosen, so the author thought about it and never saw it run wrong.
  The locked suite opens a new connection for each request, and 14 of 14 tests passed.
- **The harness's own probes did not see it.** They read a dropped connection as "could not be asked" and skip.
- The change also replaced the product's server with another framework, which the brief did not ask for. The old file is
  still in the product, unused, and the verdict warns about that file instead.
- No unit test ran at any round, and no CI file was added (M2.37). An empty `data/notes.json` shipped (M2.22).

## Features to improve

- M2.63 (new): a dropped connection after an answer is a finding, with its usual cause. Being built for the Fix batch.
- M2.37 and M2.22, both built and waiting for the deploy.
- To consider in the closing review: a change to an existing product keeps its framework unless the brief asks otherwise.
