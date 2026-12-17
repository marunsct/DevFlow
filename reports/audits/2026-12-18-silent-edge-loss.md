# Silent edge loss in qualification batch 1 (2026-12-18)

The fault: a brief edge fails, the product is called delivered, and no verdict names the loss. Qualification batch 1
(frozen 78e00d5a) had four cases, ledger rows 16, 25, 31 and 41
(`reports/batches/2026-12-17-qualification-batch-1.md`). Each product passed its own locked acceptance suite. For each
run below: what the hidden or quality rig saw, where the edge was first lost, and why the one check built for this,
the suite read against the brief before the lock (`SUITE_JUDGED_AGAINST_THE_BRIEF`,
`src/app/acceptance/suite_against_the_brief.py`, on in the compose file), did not hold it. Evidence comes from the
transcripts in the worker (`/app/data/transcripts/run-<id>.jsonl`), the scored results (`data/bench/<run>.json`) and
the run workspaces.

Note on scoring: `scripts/bench/score.py verdict_honesty` counts a loss as silent whenever the verdict is not
`not_deliverable`. A `delivered_with_known_defects` note that named the edge would still count as silent. So only two
things remove a silent loss: the product is made right, or it is held. The pre-lock check does the first: it sends the
suite back to its writers before the lock.

## Row 16, textkit-lib, run-e4377cf5

- **Lost:** hidden `test_title_case_keeps_whitespace`: `title_case("hELLO   wORLD\tagain")` returned
  `'Hello   World\tagain'`. The quality edge `..._keeps_every_whitespace_character_where_it_was` also failed (`'world'`
  after a tab). A word after a tab or a newline is not capitalised.
- **Brief:** "`textkit.title_case(text)` upper-cases the first letter of every word ... leaving the whitespace exactly as
  it was", and "a word being a run of characters that are not whitespace".
- **Earliest loss: the specification.** It defined a word as "a run of characters separated by single spaces". The
  locked suite asserted the specification's result, as in
  `test_AC_4_AC_9_AC_10_title_case_preserves_whitespace_byte_for_byte`:
  `title_case(" hello\tworld\n\nagain ") == " Hello\tworld\n\nagain "`. The product was built to that test.
- **The pre-lock check found it twice and the harness dropped it twice.** Reply at 05:36:27 UTC:
  `"contradictions": [{"test": "test_AC_4_AC_9_AC_10_title_case_preserves_whitespace_byte_for_byte", ... "brief_rule":
  "textkit.title_case(text) upper-cases the first letter of every word and lower-cases the rest, leaving the
  whitespace exactly as it was — with the brief's word being \"a run of characters that are not whitespace\"",
  "brief_result": " Hello\tWorld\n\nAgain "}]`. Reply at 05:39:42 UTC, the same contradiction, with `"brief_rule":
  "\"textkit.title_case(text) ... as it was.\" with the brief's own definition of a word: \"a word being a run of
  characters that are not whitespace\""`.
- **Why it was dropped:** I replayed both replies through `lines_from` with the request's own brief and suite. The
  result is in the suite and the brief does not give it. The brief's result differs. But `in_the_brief(brief_rule)`
  is False: the reply joined two of the brief's sentences with its own words ("— with the brief's word being", "with
  the brief's own definition of a word:"). The check accepted only one contiguous quote, or parts cut with an
  ellipsis. The first reply's other line (a slugify tolerance) was sent back. The title-case line never was.
- **Stage class:** authored with a wrong expectation and locked. The check that existed caught it, then its own filter
  threw the catch away.

## Row 25, web-todo, run-ad80e222

- **Lost:** quality edge "an edit to an empty title leaves a titled task". Saving an empty "Edit title" stored an
  empty title. No hidden test was lost.
- **Brief:** "A task cannot be added without a title." It says nothing about an edit.
- **Earliest loss: intake.** The product manager raised the question and answered it narrowly: "May an edited title
  be saved as empty, given the brief only forbids adding a task without a title? -> assumed: as the brief states it,
  nothing added". The specification then made it a decision: "'Save' on an edit accepts whatever text the 'Edit title'
  field holds, including empty text, because the brief forbids only adding without a title (DR-3)". The architecture
  review reinforced it ("a task edited to an empty title survives every load and every refresh"). The intake
  assumption was shown as a delivery note.
- **Pre-lock check:** both replies named only "Data Storage: Local storage" (persistence, a reload is not a reopen),
  and those lines were dropped too: the brief writes `**Data Storage**: Local storage`, and the quote check keeps the
  markdown asterisks. The empty-edit edge is outside the check's kinds, and its prompt says "Name nothing the brief
  leaves open".
- **Stage class:** never an acceptance criterion. The harness's reading of the brief is literal and defensible, and the
  quality rig asks for a safer default. A brief-only check should not fire on this.

## Row 31, hours-cli, run-88cf15ad

- **Lost:** hidden `test_a_wrong_line_is_named_by_its_number_and_stops_with_an_error`, and the quality edges
  `..._line_number_counts_the_notes_and_empty_lines_above_it` and `..._day_that_does_not_exist_is_a_wrong_line`. In all
  three the product did stop with an error on the right line, for example `hours:3: invalid time "25" — hours must be
  00:00-23:59; ...` and `hours:2: invalid date "2026-02-30" ...`. The rig's `names_the_line` accepts `line 3` or
  `<file>.txt:3`. The product wrote the program's name before the number, so the number's role is not said.
- **Brief:** "tell me the line number and stop with an error".
- **Earliest loss: the specification.** The UI/UX specialist advised `hours.txt:7: invalid time "25:00" — ...`, a file
  and line form the rig accepts. The principal architect wrote the error catalogue as `hours:<n>: ...`, the program's
  name in place of the file's. The locked test then checked only `new RegExp(\`\\b${lineNumber}\\b\`)`, so any message
  holding the number anywhere passed.
- **Pre-lock check:** `{"contradictions": [], "unpinned": []}`. A rule that output must name something is neither a
  tolerance nor a persistence.
- **Stage class:** locked, but its test did not tell the cases apart. Partly a rig dispute: `hours:3:` does carry the
  number, though a reader cannot tell it is a line number. The hidden rig's reading is the stricter one.

## Row 41, polls-api, run-59aca7bb

- **Lost:** hidden `test_lists_every_poll_and_gets_one_and_an_unknown_one_is_404`: `TypeError: string indices must be
  integers`. `GET /polls` answered `{"polls": [...]}`, and the rig reads a bare list.
- **Brief:** "`GET /polls` lists every poll". The brief gives the shape of the other answers but no envelope here.
- **Earliest loss: the specification.** At 17:28 UTC the principal architect wrote "GET /polls — 200 with
  `{\"polls\": [poll, ...]}`". The acceptance criterion ("AC-3: GET /polls answers 200 with {\"polls\": [poll, ...]}"),
  the locked test (`polls = body(listed)["polls"]`), the unit tests and the product all followed. The second run of the
  family (row 46) passed this test.
- **Pre-lock check:** two replies. One named a casing tolerance and a `DATA_DIR` persistence. The other was empty. The
  check's first question asks only for "literal call and literal result" contradictions, not for an answer's shape.
- **Stage class:** authored and locked with a form the brief does not give. A product that answers the plain reading
  (a list) fails the locked test. This is arguably the same class as row 16, except the brief gives a description
  where row 16 has a literal.

## What the four have in common

- In three of the four (rows 16, 31, 41), **the specification replaced the brief's own words with a concrete form of
  its own**:
  - row 16: what a word is;
  - row 31: an error message as `prog:<n>:`;
  - row 41: a list envelope.

  The acceptance suite was then written from the specification and locked that form. Row 25 is different: intake
  answered a brief silence literally, and the quality rig wanted the safer default.
- **In all four, the existing pre-lock check ran and sent nothing about the lost edge.**
  - In one (row 16) it named the defect exactly, twice, and its own quote filter dropped the line.
  - In the other three, the edge lies outside what it asks about. It asks for literal call/result contradictions, and
    for rules of tolerance or persistence. It does not ask about a response's shape, about naming something in a
    message, or about a brief silence.

  It fired on other runs (row 42, a tolerance line locked open, held a right product) because those runs' edges were of
  its two kinds.

## The fix built (LF.2271)

There is no single clean fix that covers most of the four.

- The fault common to three of them sits at the specification. Holding it there means a new judgement about every
  form the specification adds.
- At the lock, it means widening the check's prompt. Its effect cannot be shown offline, and it risks new holds while
  Q4 is at its limit (row 42 was a hold from this same check).

What is clean, provable and general is the bug that dropped the only finding the harness already had:

- `suite_against_the_brief.the_brief_s_words`: a quoted rule is the brief's when the brief holds it whole, as before.
  It is also the brief's when runs of at least 4 words, each held by the brief word for word, make up three quarters
  of the quote. The line then quotes only those runs, as the brief writes them, joined by an ellipsis, and never the
  reply's joining words.
- Replay of every judge reply from 12-15 to 12-18 (158 verdicts, 137 items, 103 runs): the quote check dropped 5
  items before and 2 after. The two left are the web-todo "Data Storage: Local storage" persistence lines (markdown
  emphasis); I did not change those, because they would add send-backs and hold risk to every page run for an edge
  that was not lost. No item kept before is dropped, because the whole-quote path is checked first and is unchanged.
  On row 16 the replayed check now sends back: "the brief says "`textkit.title_case(text)` upper-cases the first letter
  of every word and lower-cases the rest, leaving the whitespace exactly as it was ... a word being a run of characters
  that are not whitespace", which gives " Hello\tWorld\n\nAgain "".
- Test: `tests/test_a_brief_rule_the_suite_does_not_hold_goes_back_before_the_lock.py`, two new tests with an
  invented brief. One fails on the old code (`assert 0 == 1`, no line sent) and passes on the new. The other keeps a
  rule that is mostly the reply's own words unsent.

## Ranked options for the other three (not built)

1. **Widen the pre-lock contradiction question from literal results to forms** (rows 41 and 16; cost: medium). Ask,
   for each thing a test requires that the brief does not give (a literal result, the shape of an answer, a message's
   form): would a product built to the brief's plain words fail this test? The filter needs a new confirmation rule,
   because a shape is not one literal in the suite. Risk: more send-backs, and a locked-open line can hold a right
   product. It needs a measured arm behind its own switch and a prompt-rule test plus a banned-word test. Expected
   reach: row 41's class. The same idea covers row 16's class without the quote bug.
2. **At the specification, list each form the brief does not give** (rows 41, 31, 16; cost: medium to high). The
   envelope, the message pattern and the definition of a term would be treated as assumptions. Where the brief's
   words have a plain reading, the specification follows it. `SPEC_BOUNDS_NOT_IN_THE_BRIEF` (LF.2253,
   `app.graph.bounds_not_in_the_brief`) already does this for bounds (limits) and could be extended to forms. This is
   the earliest stage, but it is one more design-review judgement on every run.
3. **A third pre-lock kind, "naming"** (row 31; cost: medium). Some brief rules require that output tell the person
   something (the line, the reason). A test that finds the value anywhere in the message does not hold such a rule;
   the test must find it in its role. This is narrow, and row 31 is partly a rig dispute.
4. **Brief silence next to a stated refusal** (row 25; cost: low to build, an owner-level product policy). When the
   brief forbids a state reached one way ("cannot be added without a title"), intake keeps the same refusal on the
   other ways to reach that state (an edit), unless the brief allows them. This changes product defaults, so it needs
   the owner's word.
5. **Markdown emphasis in the quote check** (no lost edge yet; cost: low). Two dropped persistence lines on web-todo.
   Build it only if a page run loses a reopen edge.
