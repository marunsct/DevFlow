# Book numbers

I run a second-hand bookshop with a small online catalogue, and the book numbers people send me are a mess: old
ten-digit ISBNs, new thirteen-digit ones, with hyphens, with spaces, sometimes with a typo. I'd like one small Python
library called `isbn` that my catalogue scripts can import. The standard library only, please.

`is_valid(text)` returns True when the text is a correct ISBN-10 or ISBN-13, and False otherwise. Hyphens and spaces
may appear anywhere and are simply ignored. The last digit is a check digit and must be right: for an ISBN-10 the
digits are weighted 10 down to 1 and the sum must divide by 11; for an ISBN-13 they are weighted 1, 3, 1, 3, ... and
the sum must divide by 10. An ISBN-10 may end in X or x, which stands for ten. An X anywhere else, in an ISBN-13 too,
makes the text invalid, and so does any other letter or a number of digits other than 10 or 13.

`to_isbn13(text)` returns the ISBN-13 as its 13 digits with no hyphens or spaces. An ISBN-10 gets 978 in front and a
new check digit; a valid ISBN-13 comes back as its 13 digits.

`to_isbn10(text)` takes an ISBN-10 or an ISBN-13 starting with 978 and returns its 10 characters with no hyphens or
spaces, with X in the last place when the check digit is ten. An ISBN-13 starting with 979 has no ISBN-10, so that
raises a ValueError.

Both conversions raise a ValueError for any text that `is_valid` would call invalid.
