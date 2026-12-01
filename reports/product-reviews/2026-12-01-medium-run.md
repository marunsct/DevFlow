# Product review: the medium-brief run (12-01)

run-9e390449-1273-40a0-b11d-28761b6ceb16, the owner's run (thorough delivery). Qwen 3.6 35B on two llama.cpp
servers. Started 11-29; ended failed 12-01 15:28 JST in sprint 3.

## Where it ended
| Measure | Result |
|---|---|
| Criteria proven | 4 of 17 |
| Last acceptance suite | 36 of 73 tests passing (sprint 2 ended at 35 of 41) |
| Stop reason | sprint 3 ran past its time budget twice over (257 active minutes against 126), after one re-plan |

## What stopped it
- The product limits logins (20 per 15 minutes) and registrations, one server serves the whole acceptance suite,
  and the test setup raises neither limit. Earlier sprints' tests then answer 429. The harness reported this in an
  earlier sprint and again here; no fix to it could be verified.
- The criteria ask for a registration limit of 5, which a suite registering many users on one server cannot meet.
  The product still defaults to 100.
- Sprint 3's test file spends more logins. I approved that suite on 12-01 10:53 after checking only its four listed
  findings; 23 tests of earlier files then answered 429.
- Stages that loop: `technical_lead` ran 160 steps (13:03, resumed once); a sprint 3 testing stage re-read one file
  for 20 minutes; several fix stages returned no answer.

## For the Fix batch
- A product limit shared by every test (rate limits, quotas) needs a way for the test server to raise or reset it,
  stated in the contract before tests are written.
- An earlier sprint's passing test that fails once new tests lock is raised as a suite fault first.
- A stage whose request leaves too little memory to work in is split or given less.
