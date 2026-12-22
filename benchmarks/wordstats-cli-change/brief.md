# Change Brief: Word Statistics Tool - unique words, a minimum length and a checked top

## Overview
The word statistics tool in this repository is in use. Add a count of the different words, a minimum word length for
the most frequent words, and refuse a top list of no words. Everything the tool does today keeps working exactly as
it does: the same command, the same output, the same errors.

## Requirements
1. **Features**:
   - Count the different words in a text file
   - Leave words shorter than a given length out of the most frequent words
   - Refuse a `--top` that is not at least 1
2. **Compatibility**: every existing command prints and exits as it does today.

## Interface
- `--unique` prints one line, `unique: <n>`, instead of the three counts: the number of different words, words being
  compared in lower case as `--top` compares them (`The the THE` is one word). With `--json` it prints
  `{"unique": n}`.
- `--min-length N` (used with `--top`) counts only words of at least N characters in the top list; shorter words are
  left out before the list is cut to N entries. Without `--min-length` every word counts, as today.
- `--top N` with N below 1 (`--top 0`, `--top -3`) prints an error to standard error, prints nothing on standard
  output and exits with status 2.
- A word, the three counts, `--top`, `--json`, standard input as `-` and the missing-file error are as they are in the
  repository today. The change is made in this repository where the code is now; it is still run as
  `python -m wordstats <file>` from the project directory.

## Technical Constraints
- Python 3, standard library only, the existing code base

## Acceptance Criteria
- The different words are counted in lower case, in plain and JSON output
- The top list leaves out words shorter than the minimum length
- A top below 1 is an error on standard error with exit status 2
- Every existing behaviour of the tool is unchanged
