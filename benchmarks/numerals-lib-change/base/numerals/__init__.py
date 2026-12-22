"""Reference product for the numerals-lib rig check: Roman numerals both ways, standard forms only."""

__all__ = ["to_roman", "from_roman"]

_PAIRS = ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
          (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"))
_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def to_roman(n):
    if type(n) is not int:
        raise ValueError(f"not a whole number: {n!r}")
    if not 1 <= n <= 3999:
        raise ValueError(f"out of range 1-3999: {n}")
    out = []
    for value, letters in _PAIRS:
        while n >= value:
            out.append(letters)
            n -= value
    return "".join(out)


def from_roman(text):
    if not isinstance(text, str) or not text:
        raise ValueError(f"not a Roman numeral: {text!r}")
    upper = text.upper()
    if any(ch not in _VALUES for ch in upper):
        raise ValueError(f"not a Roman numeral: {text!r}")
    total = 0
    for i, ch in enumerate(upper):
        value = _VALUES[ch]
        if i + 1 < len(upper) and _VALUES[upper[i + 1]] > value:
            total -= value
        else:
            total += value
    if not 1 <= total <= 3999 or to_roman(total) != upper:
        raise ValueError(f"not a numeral in its standard form: {text!r}")
    return total
