"""Three readings of a brief the specification and the tests got wrong together (M2.46, M2.44, M2.31; always on).

Measured on three briefs, each with every hidden test passing or nearly so: "a wrong line, like an impossible time, an
end before the start or no client" became the only three reasons, and a date that cannot exist was billed; names in
order put every capital before every small letter; a search the specification ended after a week gave "none", which the
brief keeps for another case. The tests follow the specification, so they agreed with each fault. Each rule is said
where the gap is filled (the intake, the specification), and its test is asked of the writer of the acceptance suite.
"""
from __future__ import annotations

#: Said to the intake and to the specification's writer.
EXAMPLES_OPEN_A_LIST = (
    'Words of the brief such as "like", "such as" and "for example" open a list and never close it: the rule holds for '
    "every case of its kind, not only those named. A value of a stated shape that cannot exist - the thirtieth of "
    "February, a thirteenth month - is wrong too, in the input and in an option alike."
)
#: Said to the specification's writer.
NAMES_IN_ORDER = (
    "Where a person reads names in order, capitals do not count unless the brief says otherwise; a plain comparison "
    "decides only between names that differ in nothing else."
)
#: Said to the specification's writer, beside the rule on limits the brief does not state.
PAST_A_LIMIT_OF_YOUR_OWN = (
    "For each limit, rounding step or \"no result\" case you add, work out what the brief's words give just past it: "
    "if that is another answer, the limit is wrong. A search that stops early never gives the answer the brief keeps "
    "for another case."
)
#: Said to the design review.
PAST_A_LIMIT_REVIEW_RULE = (
    "For each limit, rounding step or \"no result\" case the specification adds, work out what the brief's words give "
    "for a value just past it. Where that is another answer, it is a major finding: name the value and both answers.\n"
)
#: Said to the writer of the acceptance suite.
FOR_THE_SUITE = (
    '- Where the brief gives a rule with examples ("like", "such as", "for example"), one test holds a case of the '
    "same kind that the brief does not name; a value of a stated shape that cannot exist is such a case. Where the "
    "specification adds a limit the brief does not state, one test holds a value just past it to what the brief's "
    "words give. Where a person reads names in order, one test uses names that differ in capitals.\n"
)

__all__ = ["EXAMPLES_OPEN_A_LIST", "FOR_THE_SUITE", "NAMES_IN_ORDER", "PAST_A_LIMIT_OF_YOUR_OWN",
           "PAST_A_LIMIT_REVIEW_RULE"]
