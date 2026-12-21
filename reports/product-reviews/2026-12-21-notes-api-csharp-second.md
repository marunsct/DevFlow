# notes-api-csharp, 2026-12-21 (second run)

run-3c6d30fd, `Qwen4 35B A3B GSQ-RCO` (`:2001`), frontier off. Finished 23:15 JST, about 161 active minutes. The first run of this
family today scored 9/9, 8/8 as well.

| Hidden tests | Quality tests | Handoff | Silent loss |
|---|---|---|---|
| 9/9 | 8/8 | all present | none |

## What worked

Every hidden and quality test passes and all 13 locked tests pass; the locked suite noticed 8 of 12 conclusive deliberate
changes (0.67).

## What did not

- **The harness's own verdict was "not deliverable", the second today** though the hidden tests pass. At release the CI file's
  own test command failed on the unchanged product: four unit cases hand the parser text that is not valid JSON (a real tab
  or newline, or an unescaped quote, inside the JSON string), so they fail against a correct product.
- Three blocking review findings stayed open: the id gate accepts `+1` and ` 7 ` (so `GET /notes/+1` answers 200 where the
  specification says 404), and the README still carries the three defects the documentation work order was to fix, so a
  stranger cannot install, start or test the product as written. Six defects left open (mean 1.0), one fix reverted.
- Locked tests miss a non-integer id on PUT and DELETE, a title of another JSON type, text with quotes or newlines, and the
  restart tests' timeouts are unmeasured.

## Added value

A working C# notes service whose release honestly says it is not deliverable: the unit tests and the README are wrong, the
hidden tests do not see it.
