"""Reference product for the isbn-lib rig check: ISBN-10 and ISBN-13 checks and conversions."""

__all__ = ["is_valid", "to_isbn13", "to_isbn10"]


def _clean(text):
    if not isinstance(text, str):
        return ""
    return text.replace("-", "").replace(" ", "")


def _check10(first9):
    total = sum(int(d) * w for d, w in zip(first9, range(10, 1, -1)))
    value = (11 - total % 11) % 11
    return "X" if value == 10 else str(value)


def _check13(first12):
    total = sum(int(d) * (1 if i % 2 == 0 else 3) for i, d in enumerate(first12))
    return str((10 - total % 10) % 10)


def _kind(text):
    s = _clean(text)
    if len(s) == 10 and s[:9].isdigit() and s[:9].isascii() and (s[9].isdigit() or s[9] in "Xx") and s[9].isascii():
        s = s[:9] + s[9].upper()
        return (10, s) if _check10(s[:9]) == s[9] else (None, s)
    if len(s) == 13 and s.isdigit() and s.isascii():
        return (13, s) if _check13(s[:12]) == s[12] else (None, s)
    return (None, s)


def is_valid(text):
    return _kind(text)[0] is not None


def to_isbn13(text):
    kind, s = _kind(text)
    if kind == 13:
        return s
    if kind == 10:
        body = "978" + s[:9]
        return body + _check13(body)
    raise ValueError(f"not a valid ISBN: {text!r}")


def to_isbn10(text):
    kind, s = _kind(text)
    if kind == 10:
        return s
    if kind == 13:
        if not s.startswith("978"):
            raise ValueError(f"an ISBN-13 starting with {s[:3]} has no ISBN-10")
        return s[3:12] + _check10(s[3:12])
    raise ValueError(f"not a valid ISBN: {text!r}")
