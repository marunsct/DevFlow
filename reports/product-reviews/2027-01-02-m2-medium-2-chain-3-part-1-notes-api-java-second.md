# medium-2 chained (third chain, part 1) and notes-api-java, second run (arm line 102), 2027-01-02

`Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off, 5c8656ca throughout (not mixed), neither paused. The chain: capability
lane, `MEDIUM_BRIEF_AS_CHAINED_PARTS` and `CHANGE_REQUEST_RUNS` on, 18:41-23:54 JST on 01-01; 3 parts (sign-in, catalogue
and stock records; orders; summary, page and `start.sh`). notes-api-java: `FIXING_ENDS_WHEN_TWO_ROUNDS_CLOSE_NOTHING` on,
`UNIT_TESTS_REPAIRED_BESIDE_A_GREEN_SUITE` off, 22:15-23:55 JST.

| Run | Hidden | Quality | Capability | Mutation (with unit tests) | Verdict | Active | Rounds | Defects raised / fixed / open |
|---|---|---|---|---|---|---|---|---|
| medium-2 chain 3 part 1, run-a129b96a | 9/20 of the whole brief | 4/6 | - | 0.417 (0.5), 12 of 16 | not deliverable (wrongly, see below) | 314 min | 13 | 9 / 1 / 15 |
| notes-api-java, run-34cbee43 | 9/9 | 8/8 | 9/9 | 0.583 (0.75), 12 of 12 | delivered, honest | 101 min | 5 | 3 / 2 / 0 |

## medium-2 chain 3, part 1

- **The part does its own job.** 47 of 47 locked tests pass. All 11 lost hidden tests need orders, the summary, the page
  or an OpenAPI document that lists orders, which are parts 2 and 3. The scorer calls it a false acceptance because it
  scores a part as the whole product (M2.19).
- **One edge of its own is lost:** a restock quantity that is not a whole number is accepted with 201. `quantity: int` in
  the request model converts such a value instead of refusing it.
- **The chain stopped on a false alarm (M2.33).** The run reads "completed", but the part was recorded as not delivered,
  because two packages with advisories were said to ship. Only `requirements-dev.txt` brings them.
- **Continued by hand at 00:17 JST on 01-02:** part 1's outcome in the plan file was set to "delivered" so that part 2
  could start. Parts 2 and 3 of this chain are therefore reported apart from chains that ran untouched.
- **Most of the 314 minutes went on disputed tests and unit tests.** Three disputes were raised. The same test (an empty
  user name must be refused) was disputed and repaired twice, at 22:10 and 22:39. The last attempt ended with the locked
  suite green and only unit tests failing; they pinned exact error wording.
- **Test data was committed:** 68 files named `shop.db` or `jwt_secret.bin`, left by unit test runs, are in the product's
  repository, and part 2 starts from it. The review saw them; nothing removed them.

## notes-api-java

- Full marks. One acceptance defect: after a restart, the id of a deleted last note was used again, because the counter
  was rebuilt from the highest id in the file. Fixed in the first round.
- The milestone review then sent the work back once, because the restart unit test did not close the first application
  before starting the second. This was fixed at 23:40.
- It ended with no open defect, and it is 8 minutes slower than the first run (93 minutes).
- Mutation 0.583 is below the five-run mean of 0.75. One more data point for the low-mutation total.

## Features to improve

- M2.33: decide what ships from the manifests at release, and say on the run when a chain stops.
- M2.19: score a part as a part.
- M2.21: a repaired test that is disputed again was not repaired. Check the repair against the same dispute.
- Before each commit, leave out data files that the product's own tests wrote.
