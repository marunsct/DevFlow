# Change Brief: Text Toolkit Library - a slug separator, initials and a reading time

## Overview
The text toolkit library in this repository is in use. Let a slug use a separator other than a hyphen, and add two
helpers: the initials of a text and the minutes it takes to read. Everything the library does today keeps working
exactly as it does: the same functions, the same answers, the same errors.

## Requirements
1. **Features**:
   - Make a slug with a chosen separator
   - Give the initials of a text
   - Give the reading time of a text in whole minutes
2. **Compatibility**: every existing call answers as it does today.

## Interface
- `textkit.slugify(text, separator="-")` turns each run of characters that are not letters or digits into a single
  `separator` instead of a hyphen, with no separator at either end: `slugify("Hello, World!", separator="_")` is
  `"hello_world"`, and `separator=""` joins the words with nothing. Without `separator` it answers as today.
- `textkit.initials(text)` returns the first character of every word, upper-cased and joined with nothing, a word
  being a run of characters that are not whitespace (as `word_count` counts them): `initials("ada  lovelace\tbyron")`
  is `"ALB"` and `initials("")` is `""`.
- `textkit.reading_time(text, words_per_minute=200)` returns the minutes it takes to read the text as a whole number,
  rounded up: 201 words at 200 a minute take 2 minutes, and a text with no words takes 0. A `words_per_minute` below
  1 raises `ValueError`.
- `word_count`, `truncate` and `title_case`, and `slugify` without a separator, are as they are in the repository
  today. The change is made in this repository where the code is now; the package is still imported as
  `import textkit`.

## Technical Constraints
- Python 3, standard library only, the existing code base

## Acceptance Criteria
- A slug uses the separator it is given, and a hyphen when none is given
- Initials and reading times are exactly as the interface says, including the examples
- A reading speed below 1 raises ValueError
- Every existing behaviour of the library is unchanged
