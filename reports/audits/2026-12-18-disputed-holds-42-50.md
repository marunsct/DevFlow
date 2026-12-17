# Disputed holds, qualification batch 1: rows 42 and 50 (2026-12-18)

Both rows were `not_deliverable` with the hidden suite at 9/9. The question was whether the hold was right, meaning
the product really breaks the brief on the edge named. Method: read the brief and the run's `completion_gaps` and
`NON-DELIVERABLE.json`, copy the delivered workspace out of the worker (read-only), start it with its own
`sh start.sh` on a free port with a fresh `DATA_DIR`, and send the named edges to it directly. The product was not
edited.

**Correction to the ledger.** The ledger and the result note describe both holds by their *informational* notes
("the suite was locked with this still open"). Those notes do not block. Each run's `NON-DELIVERABLE.json` lists
exactly one blocking gap, and in both runs that gap was a false alarm raised by a release check.

## Row 42: league-api, run-9a01799a (first pass). The hold was wrong.

**What blocked it.** This gap, and only this gap: "At release the stranger replay fails: the README start line fails
as written: `PORT=3000 sh start.sh` ... - `GET /health` answered 404. It printed: five-a-side-league-table-service
listening on 127.0.0.1:47369".

**What the product did** (fresh `DATA_DIR`, port 47811):

| Request | Answer |
|---|---|
| POST /teams `red lions` | 201 |
| POST /teams `Red Lions`, `RED LIONS` | 409, 409 |
| POST /teams `Blue Owls`, then `blue owls` and `  Blue Owls ` | 201, then 409, 409 |
| GET /teams | 2 teams |
| POST /matches home `RED LIONS`, away `blue OWLS` | 201, stored as `red lions` / `Blue Owls` |
| POST /matches `Red Lions` against `red lions`, both ways round | 400 each (`a team cannot play itself`); nothing saved |
| Unknown team | 400 |
| GET /table | correct |
| After a restart | teams and matches kept |
| GET /health | 404 |

**What the brief says.** "two teams can't share one: "Red Lions" and "red lions" are the same name. Refuse ... a name
already taken with 409." and "Refuse with 400, and save nothing, a match naming a team we don't have, a team playing
itself". The brief names no health route.

The product keeps every case edge the informational note worried about. The blocking 404 is the answer the run's own
contract promised. Its line AC-8 says "GET /health no health endpoint exists in this product; `/health` is an unknown
path and answers 404 ... -> 404", and the product's README says the same.

**Why the harness was wrong.** `stranger_replay.the_route_to_ask` took *any* contract GET line whose path contains
"health" as the readiness route and demanded success there, even when the line's only status is 404. The product
started, printed its address and answered 404 as specified. The replay read this as "the product the README started
answers with an error", which `completion_verdict` keeps as a blocking gap.

**Fix, in this branch.** A health line whose every stated status is 400 or above is no longer the route asked. The
replay falls through to the first listed route with no parameter, which is `GET /teams` here. Test:
`tests/test_a_contract_line_saying_there_is_no_health_route_is_not_what_the_replay_asks.py`. It fails on the old code
and passes on the new. On the run's own locked contract, the route asked changes from (`/health`, must succeed) to
(`/teams`, short of 500). Since this was the run's only blocking gap, the run would have been delivered.

**The rig.** `quality/test_league_quality.py` already tests a duplicate in other capitals on POST /teams, in both
directions, and self-play in one spelling. Neither the hidden nor the quality suite tests:

- POST /matches naming a registered team in another case (it must resolve, 201);
- self-play written in two cases (it must be 400).

This product passes both, so nothing was lost here. The hold was wrong, so no rig test was written. This is optional
work for a later rig edit.

## Row 50: guestbook-app, run-23075211 (second pass). The hold was wrong.

**What blocked it.** This gap, and only this gap: "At release a harness probe still finds: ... `message` sent as 19599
characters over 400 lines was refused with 400 (it said: {"error":"Message must be at most 280 characters"}); the brief
sets no maximum length for `message`, so a value that long is kept whole."

**What the brief says.** "An entry needs a name and a message: one that is empty or only spaces is refused, and a
message may be at most 280 characters (exactly 280 is fine). The server answers 400 to anything it refuses and saves
nothing". The brief *does* set the cap. Both the ledger ("a cap the brief never sets") and the result note ("breaks
the brief on a long message") repeated the probe's misreading.

**What the product did** (fresh `DATA_DIR`, port 47812):

| Check | Result |
|---|---|
| `message` of 280 characters | 201 |
| `message` of 281, 1000 and 19599 characters | 400 `Message must be at most 280 characters`; the entry count did not change |
| `name` of 1000 characters | 201 (the brief sets no limit on `name`; the design-review finding about a `name` limit is not in the product) |
| A multi-line message of 280 characters | 201, stored whole |
| Fresh page session (headless Chromium) | Signed a marker entry with message `<b>hello</b>` in one browser context and closed it. A new context opening `/` showed the marker as the first entry before anything was typed. The text read `<b>hello</b>`, with no `<b>` element in the list. |
| Server restart, then a fresh context | Every entry still listed, newest first |
| A 1000-character message signed through the page | Refused: the status read the server's message and no entry was added |

The product meets the brief on every edge named, the informational fresh-session note included.

**Why the harness was wrong.** The brief is hard-wrapped, and the wrap falls in the middle of the rule:
"a message may be at most 280⏎characters". `interface_contract._fields_a_rule_names` split clauses on every newline, so
"at most 280" and "characters" were never read together. `fields_held_to_a_ceiling` returned no fields, and the
round-trip probe judged the brief to set no limit on `message`. That probe is the class that "keeps blocking" in
`completion_verdict`. The harness's fixer was told to take out the brief's own limit. The fix was reverted, so the
product stayed right and the run stayed held.

**Fix, in this branch.** A line break inside a hard-wrapped sentence is read as a space before clauses are split. The
break counts as inside a sentence when the line before has words and the next line goes on in lower case or with a
number. It does not count when the next line is a list item, a numbered item, a heading, a table row or a `key:`
line. Clauses the specification check rejoins are now separated by a blank line, so they stay apart.

Test: `tests/test_a_length_rule_wrapped_across_a_line_still_holds_its_field.py`. Three wrap positions and the
specification-against-brief check fail on the old code and pass on the new. A guard checks that key lines, bullets,
numbered items and blank lines stay apart. On the run's own kept brief and locked contract, the probe's case changes
from `held: []` to `held: ['message']`. A 400 on a held field is a refusal the brief allows, so this run's only
blocking gap goes. The fix applies equally to floors ("must not be⏎empty").

**The rig.** The hidden suite already covers both edges. "the API refuses a message longer than 280 characters with
400 and saves nothing" tests the cap. "an entry is kept after a reload and shows in another browser" tests the fresh
session through `browser.newContext`. The quality suite tests exactly 280. Nothing is missing, and no rig edit was
made.

## Q4 with this evidence

Both holds were false alarms raised by release checks, not rig misses. The stricter scoring of batch 1, 2 of 50 right
products held, stays as recorded: this audit does not change batch 1's ledger. Both fixes are post-batch changes and
apply from the repeat batch.

## Does the text the user sees say which edge is untested and what a test would show?

- **The untested-edge notes are specific already.** Each "Held to the brief's own rule ..." note quotes the brief,
  names the edge and the locked tests that cannot tell the cases apart, and gives "A method that does: ..." with
  exact requests and expected statuses. Two small faults: a doubled full stop ("apart.. Every place") in both runs,
  and the notes are filed as *informational*, so a reader can take them for the hold reason, as the ledger did. They
  are not the hold reason.
- **The text that actually held the product is not specific about its evidence.** It states the check's conclusion
  as fact and leaves out what the conclusion rested on, so a misreading cannot be seen in the text. Suggested wording,
  not changed here (copy only; the owner's call):
  - Replay: "... `GET /health` answered 404, **where the contract's own line for it expects 404** ...". This would
    have shown the false alarm on its face. With the fix, this case no longer arises.
  - Round-trip probe: "... the brief, as read, holds `message` to no most length (**its sentences naming `message`:
    "…a message may be at most 280 characters…"**) ...". Quoting the sentences read lets the reader spot a misread
    limit at once.

## Committed (branch `worktree-agent-af666493f35cd5162`, not merged)

- `src/app/acceptance/stranger_replay.py`: a health line that only refuses is not the readiness route.
- `src/app/acceptance/interface_contract.py`: hard-wrapped sentences are read whole by the field-rule reader.
- The two tests named above. Both were run against the old code and fail there.
- The 143 test files that touch `interface_contract`, `stranger_replay` or `round_trip_probe` pass: 1237 passed, 12
  skipped. The full suite was not run.
- No fix-log (LF) row was added and `docs/STATE.md` was not changed. The merging session assigns the numbers, to
  avoid clashes.
