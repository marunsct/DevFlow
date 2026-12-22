# Change Brief: numerals - small letters, a yes/no check and adding numerals

## Overview
The `numerals` library in this repository is in use by my layout scripts. Let it write numerals in small letters for
page numbers, check a piece of text without raising, and add two numerals together. Everything the library does today
keeps working exactly as it does: the same functions, the same answers, the same errors.

## Requirements
1. **Features**:
   - `to_roman` can write small letters when asked
   - A check that says whether a piece of text is a numeral, without raising
   - Adding two numerals, giving a numeral
2. **Compatibility**: every existing call answers as it does today.

## Interface
- `to_roman(n, lower=False)`: with `lower=True` it returns the same numeral in small letters (`to_roman(14,
  lower=True)` is `"xiv"`); without it, or with `lower=False`, capital letters as today. Every number it refuses today
  it still refuses with a ValueError, whatever `lower` is.
- `is_roman(text)` returns `True` when `from_roman(text)` would read the text and `False` otherwise: it never raises,
  whatever it is given (`is_roman("xiv")` is `True`; `is_roman("IIII")`, `is_roman("")` and `is_roman(5)` are
  `False`). It returns a bool, never another truthy or falsy value.
- `add_roman(a, b)` takes two numerals as text, read as `from_roman` reads them (so any case), and returns their sum
  written as `to_roman` writes it, in capital letters (`add_roman("XIV", "vi")` is `"XX"`). It raises a ValueError when
  either is not a numeral `from_roman` reads, or when the sum is above 3999.
- All three are importable from the package: `from numerals import to_roman, from_roman, is_roman, add_roman`. The
  change is made in this repository where the code is now; every other function, answer and error is as it is today.

## Technical Constraints
- Python, the existing code base, the standard library only

## Acceptance Criteria
- Numerals can be written in small letters, and refusals are unchanged
- The check answers True or False for anything, without raising
- Two numerals add up to the right numeral, and a sum past 3999 or a bad numeral is refused
- Every existing behaviour of the library is unchanged
