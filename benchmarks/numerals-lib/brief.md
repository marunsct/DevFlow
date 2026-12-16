# Roman numerals

I make clock faces and chapter headings for printed booklets, and I keep converting numbers to Roman numerals and back
by hand. I'd like one small Python library called `numerals` that my layout scripts can import. The standard library
only, please.

`to_roman(n)` takes a whole number from 1 to 3999 and returns its Roman numeral in capital letters, written the
standard way: I, V, X, L, C, D and M are 1, 5, 10, 50, 100, 500 and 1000, and 4, 9, 40, 90, 400 and 900 are IV, IX,
XL, XC, CD and CM, so 1994 is MCMXCIV and 3999 is MMMCMXCIX. Zero, negative numbers and numbers above 3999 raise a
ValueError. to_roman raises a ValueError for anything that is not an int: True and False, floats such as 2.5 or 3.0,
and text such as "5".

`from_roman(text)` does the opposite and returns the number as an int. It accepts upper, lower or mixed case, so
`mcmxciv` is 1994 too. It reads only numbers from 1 to 3999, and only the form to_roman writes: a numeral never appears
four times in a row (IIII is not 4), a smaller numeral may stand before a larger one only in the six pairs IV, IX, XL,
XC, CD and CM (so VX, IC and XM are wrong), and IIX, XIIII, VV, LL, DD or IVI each raise a ValueError. Empty text, or
any character that is not one of the seven letters, raises a ValueError, and so does anything that is not text.
