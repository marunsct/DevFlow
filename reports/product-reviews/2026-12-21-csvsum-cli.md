# csvsum-cli, 2026-12-21

run-9b0de660, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 13:26 JST, about 89 active minutes (host off 386
minutes in the middle; LF.2324).

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 6/6 | all present | none |

## What worked

Every hidden and quality test passes and all 19 locked tests pass.

## What did not

- `requirements.txt` holds a verbatim copy of `csvsum/cli.py` (90 lines), not a dependency list; the milestone review
  rated it [major] and it was recorded minor and left open. The same pattern, a review finding filtered below its
  severity, appeared in isbn-lib and notes-api-stale-knowledge today.
- Eleven interface-contract lines were not checked.
- **The mutation check measured nothing:** all 37 deliberate changes turned all 19 locked acceptance tests red at once
  (0 conclusive), though the same kind of change run by hand against the product's own unit tests leaves them green.
  Open question for the next check: the copy the mutation step runs the acceptance suite in fails as a whole for this
  product (a copied `.venv`, or a command that still points at the original folder).

## Added value

A working CSV summary command with README; a stray source copy in the dependency file.
