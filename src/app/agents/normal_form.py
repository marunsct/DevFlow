"""A group of values compared in a normal form is reported in that form (LF.1317).

Measured on two runs of one brief ("Words are compared in lower case"): the products counted case-insensitively and
printed each word as first read ("The 3"); the hidden tests expecting "the 3" failed (2 of 8 each) while the runs' own
locked suites passed. The architect's comparison rule (LF.780) and the suite writer's (LF.1255) did not reach the code
that groups the values: the builders were never told which spelling a group is reported in.

`A_GROUP_IN_ITS_NORMAL_FORM` is one sentence, said where the interface is designed (the principal architect) and where
the grouping is written (the builders of product code, and each product file's draft). The acceptance suite's matching
rule is `app.acceptance.requests.TESTS_ASSUME_ONLY_WHAT_THEY_MADE`.

`THE_FORM_THE_BRIEF_S_RULE_NAMES` (LF.2147) is said where a specification is judged (the design review) and where its
contradictions are settled (`specification_rulings`); `a_form_the_brief_never_names` finds a ruling that would show a
value as read where the brief's rule names a normal form, and the harness records the other side instead.
"""

from __future__ import annotations

import re

A_GROUP_IN_ITS_NORMAL_FORM = (
    "Where the product groups or counts values that are compared in a normal form - in lower case, trimmed, accents "
    "folded - it reports each group in that normal form, never in the spelling it read first: a group has no single "
    "original spelling. Only where the brief says which spelling to show is that one shown."
)

#: Told to the design review and to the call that settles the specification's contradictions (LF.2147). Measured on
#: one run: the brief said values are compared in lower case and showed each output line as the value and its count;
#: the specification showed the lower-cased value, the review rated that a major finding ("the brief fixes the
#: comparison, not the printing"), and a ruling then had each value shown as first read, in its own spelling - a
#: requirement the brief never states. The hidden tests, written from the brief, expected the lower-cased value.
THE_FORM_THE_BRIEF_S_RULE_NAMES = (
    "Where the brief states a rule that puts values in one form or order - compared in one letter case, trimmed, "
    "white space collapsed, accents folded, rounded, sorted - and does not say whether a value is shown in that form or as "
    "it was read, the brief's words decide it: the value is shown in the form its rule names. Showing it as it was "
    "read - its first spelling, its own spacing, its full precision, its input order - is a requirement the brief "
    "never states, never the plainer reading.\n"
)

#: Each normal form a brief's rule can name, by what it is called: "compared in lower case", "trimmed", "rounded to".
_FORMS: dict[str, re.Pattern[str]] = {
    "letter case": re.compile(
        r"\b(?:lower|upper)[\s-]?cas(?:e|ed|ing)\b|\b(?:lower|upper)cas\w*|\bcase[\s-]?insensitiv\w*"
        r"|\bignor\w*\s+(?:the\s+|letter\s+)?case\b|\bcase[\s-]?fold\w*|\bcasefold\w*", re.I),
    "surrounding white space": re.compile(
        r"\btrim(?:s|med|ming)?\b|\bwhite\s?space\s+(?:is\s+|are\s+)?(?:collapsed|normali[sz]ed|stripped|removed)"
        r"|\bstrip\w*\s+(?:of\s+)?(?:leading|trailing|surrounding)", re.I),
    "accents": re.compile(r"\baccents?\s+(?:are\s+|is\s+)?(?:folded|stripped|removed|ignored)|\baccent[\s-]?insensitiv\w*"
                          r"|\bdiacritics?\b", re.I),
    "rounding": re.compile(r"\bround(?:ed|s|ing)?\s+(?:to|half|down|up)\b", re.I),
}
#: A statement keeping the form a value was read in: "in its own spelling", "the original casing", "verbatim".
_THE_FORM_READ = re.compile(
    r"\boriginal\s+(?:spelling|casing|case|capitali[sz]ation|form|spacing|white\s?space|precision)"
    r"|\b(?:its|their)\s+own\s+(?:spelling|casing|case|capitali[sz]ation|form|spacing|precision)"
    r"|\b(?:first[\s-]?(?:seen|read|appearing|occurring|encountered)|input)\s+(?:spelling|casing|case|capitali[sz]ation|form)"
    r"|\bpreserv\w*\s+(?:the\s+|its\s+|their\s+)?(?:input\s+|original\s+)?"
    r"(?:case|casing|capitali[sz]ation|spelling|spacing|white\s?space|precision)"
    r"|\bas\s+(?:it|they)\s+(?:was|were|is|are)\s+(?:written|typed|entered)\b|\bverbatim\b|\bunrounded\b|\buntrimmed\b",
    re.I)
#: A clause saying what is not done: "never in its original spelling", "rather than the original casing".
_NEGATED = re.compile(r"\b(?:not|never|rather\s+than|instead\s+of|no)\b[^.;,]{0,60}", re.I)
#: A statement naming a normal form without saying which: "the normalised key".
_NORMALISED = re.compile(r"\bnormali[sz]ed\b", re.I)


def keeps_the_form_read(text: str) -> bool:
    """Whether `text` has a value kept in the form it was read in, not only says it is not. Pure."""
    return bool(_THE_FORM_READ.search(_NEGATED.sub(" ", str(text or ""))))


def forms_named(text: str) -> list[str]:
    """The normal forms `text` names, in `_FORMS`'s order. Pure."""
    return [name for name, pattern in _FORMS.items() if pattern.search(str(text or ""))]


def a_form_the_brief_never_names(stands: str, gives_way: str, brief: str) -> str:
    """The normal form a ruling sets aside for a form the brief never names, or "" when it does not (LF.2147). Pure.

    So when the statement that stands keeps values in the form they were read in, the one that gives way shows them
    in a normal form the brief's own rule names (or "the normalised" one), and the brief nowhere keeps a value as read.
    """
    if not brief or not keeps_the_form_read(stands) or keeps_the_form_read(gives_way) or keeps_the_form_read(brief):
        return ""
    named = forms_named(brief)
    shown = forms_named(_NEGATED.sub(" ", gives_way))
    for form in named:
        if form in shown or (_NORMALISED.search(gives_way) and len(named) == 1):
            return form
    return ""


def for_a_draft(path: str) -> str:
    """The sentence for a product file's draft; "" for a test, a document or a configuration file."""
    from app.analysis.file_kinds import classify_file

    return A_GROUP_IN_ITS_NORMAL_FORM if classify_file(path) == "application" else ""


__all__ = ["A_GROUP_IN_ITS_NORMAL_FORM", "THE_FORM_THE_BRIEF_S_RULE_NAMES", "a_form_the_brief_never_names",
           "for_a_draft", "forms_named", "keeps_the_form_read"]
