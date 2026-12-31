# notes-api-rust, second run (Measure run 2, queue line 57), and the worker memory kill, 2027-01-01

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed). LF.2338 on, the two-rounds stop off.
04:54-06:09 JST, not paused.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| notes-api-rust, run-7a55970d | 9/9 | 8/8 | 9/9 | 1.0, 2 of 2 - thin | delivered with known defects, honest | 75 min | 5 | 3 / 1 / 1 |

## What happened

- Full marks. The language service caught two compile faults in rounds 0 and 1 (an unresolved `crate::routes`
  import, and `SqliteStore` defined twice); both were fixed.
- At release 2 unit test files did not compile (for example, `routes_test.rs`: `body` does not live long enough).
  They were moved aside so the other unit tests could run. The product itself compiles and passes every hidden test.
- The scorer tried only 2 mutations, too thin to compare. On Rust products the mutation step keeps reaching fewer
  changes than elsewhere (the earlier note under M2.5).

## The worker memory kill at 06:14 JST

- Five minutes after this run finished, the Docker VM fell to 573 MB and the kernel killed a worker pool process
  (`ForkPoolWorker-4`), which had been idle. The RAM guard then paused the newest run (web-todo-react) at 06:15. It was
  resumed at 06:19, after this run was scored. No run lost work.
- Cause, from the samples: the worker's ten pool processes held 480-590 MB each when idle, about 5.5 GB of the
  9.9 GB VM, with six runs live. Filed as M2.14: recycle a child once it grows past a bound, keeping the concurrency
  of 10. Adding 2-4 GB to the Docker VM (an owner setting) also gives the room back.
