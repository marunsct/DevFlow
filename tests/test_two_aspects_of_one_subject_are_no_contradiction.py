"""Two statements about different aspects of one subject are not "opposite things" in the specification.

Measured on frozen batch runs of three families (a Python command, a C# service, a Python library): after LF.2201 the
design review still left open "The specification says opposite things on ..." points that were all false when read in
full, and each run carried them to an escalation and the release as known risks. The shapes, from the runs' own text:

- a subject joined by a hyphen to the noun it describes: "No graceful-shutdown drain is required" (the drain, not
  graceful shutdown), "no module-level mutable state", "no character-class restriction beyond `isalnum()`";
- what one file lists: "`requirements.txt` declares no runtime dependency" beside "Runtime dependency: Python >= 3.10";
- what some other thing is not: "pytest ... never a runtime dependency of the product";
- a field of an error case's record: "condition: The `file` positional argument is not supplied ...; unchanged: ...
  Standard input is not read";
- input the product ignores is no part it states: "Unknown members and extra properties ... are ignored on load";
- a phrase that is a denial itself: "prints nothing" said by both statements;
- a phrase that only begins a file's name: "writes notes" in "writes notes.json".

The pairs below are captured from those specifications; denials of something of the whole product are still caught.
"""
from __future__ import annotations

import pytest

from app.graph import design_revision_cross_checked as cross

# (subject, section, statement, other section, its statement), as the runs' specifications wrote them.
CAPTURED = [
    ('standard input', 'acceptance_criteria',
     'AC-5: The file argument `-` causes the text to be read from standard input; all output rules apply unchanged. '
     'Standard input is the source only when the argument is `-`; when a real path is given, standard input is never '
     'read.',
     'error_catalogue',
     "id: ERR-1; condition: The `file` positional argument is not supplied (the user runs `python -m wordstats` with "
     "no argument).; detection: argparse sees a missing required positional argument.; message: argparse's standard "
     "usage error on stderr: the usage line followed by `error: the following arguments are required: file`.; "
     "exit_status: 2; stdout: empty; stderr: argparse usage line and error line; unchanged: No file is opened. "
     "Standard input is not read (stdin is the source only via `-`). No output is produced beyond argparse's usage "
     "error."),
    ('runtime dependency', 'configuration',
     "Runtime dependency: Python >= 3.10 (the environment provides CPython 3.12.16). No minimum is imposed beyond what "
     "the standard-library features used require; 3.10 is the declared floor matching pytest 9.2.0's requirement and "
     "the project's `requires-python` setting.",
     'decisions',
     "Standard library only for the product; pytest as the sole test-only dependency: The product imports only from "
     "the Python standard library (`argparse`, `re`, `json`, `collections`, `dataclasses`, `io`, `sys`, `typing`); "
     "`requirements.txt` declares no runtime dependency. `pytest>=9.2.0` is declared in `requirements-dev.txt` as a "
     "test-only dependency and is never imported by product code. Minimum Python is 3.10, matching pytest 9.2.0's "
     "requirement and the environment's 3.12.16."),
    ('graceful shutdown', 'reliability_and_observability',
     "Graceful shutdown: the product relies on ASP.NET Core's default graceful shutdown via SIGTERM/SIGINT (dotnet run "
     "forwards these). Because every mutation is persisted atomically before its response is sent, there is no "
     "buffered write to lose on shutdown.",
     'deployment',
     'Shutdown: the process exits when Kestrel stops. No graceful-shutdown drain is required; every mutation is '
     'written to disk (atomic rename completed) before the response is sent, so a kill at any point leaves either the '
     'old or the complete new file.'),
    ('extra properties', 'data_contracts',
     'NoteFile (on-disk format at $DATA_DIR/notes.json): JSON object — nextId: integer (service-maintained; a missing '
     'or non-positive stored value is repaired to max(stored id) + 1, or 1); notes: array of Note objects in ascending '
     'id order. Unknown members and extra properties inside entries are ignored on load; an entry missing "body" loads '
     'as body "". Rewritten in full on every mutation via notes.json.tmp in the same directory, flushed, then moved '
     'over notes.json. Missing file = empty store (nextId 1, notes []), not an error; a file that exists but cannot be '
     'parsed stops startup with the file path in the error message, file untouched. Example: {"nextId": 4, "notes": '
     '[{"id": 1, "title": "shopping", "body": "milk, eggs"}, {"id": 3, "title": "call mom", "body": ""}]}.',
     'test_cases',
     'AC-12 (every returned note has the shape {id: integer, title: string, body: string}): on every 200 or 201 '
     'response that contains a note, parse the JSON and assert exactly three keys (id, title, body), id is a number '
     'with no fractional part, title is a string, body is a string — no extra properties.'),
    ('writes notes', 'specialist_advice_and_decisions',
     'DB-8: adopted - decisions (Atomic write-under-lock persistence). One lock guards every read-modify-write; '
     'Persist() writes notes.json.tmp, flushes, then File.Move-overwrites notes.json, all under the lock, before the '
     'handler returns.',
     'decisions',
     'Validation: a title is required and is empty once trimmed; body optional; no other rules added: POST/PUT rule, '
     'verbatim: 400 when title is absent, null, "", or only whitespace once trimmed; any other title accepted '
     'verbatim; body absent/null/"" stored as ""; non-string title/body, malformed JSON or non-object body -> 400; '
     'unknown members ignored; a refused request never writes notes.json and never changes an existing note (PUT '
     'validates the body before the lookup).'),
    ('character class', 'domain_model',
     "The character class for `slugify` is defined by Python's own `str.isalnum()` predicate applied to the "
     "lower-cased text; no Unicode normalisation, transliteration, or ASCII-only restriction is added beyond what the "
     "brief states. The definition of 'whitespace' and 'word' for both `word_count` and `title_case` is the same: "
     "whitespace is any character for which `str.isspace()` is True, and a word is a maximal run of non-whitespace "
     "characters. No limit the brief does not state — no maximum text length, no count cap, no format restriction — "
     "is imposed anywhere.",
     'api_and_event_contracts',
     "`textkit.slugify(text: str) -> str` — returns the text's letters and digits in lower case, with each run of any "
     "other characters turned into a single hyphen and no hyphen at either end. Definition of 'letter or digit': a "
     "character `ch` of `text.lower()` for which `ch.isalnum()` is True; every other character (whitespace, "
     "punctuation, symbols, underscores) is a separator. Algorithm, exactly: iterate over `text.lower()`; for each "
     "character, if `ch.isalnum()` append it, else append `'-'` only if the output so far is non-empty and its last "
     "character is not `'-'`; finally drop trailing `'-'` characters (`result.rstrip('-')`). Raises nothing for any "
     "`str`, including `''`. No length limit, no character-class restriction beyond `isalnum()`, no Unicode "
     "normalisation."),
    ('module level', 'data_flows',
     'Test suite flow: pytest collects test files from `textkit-project/tests/` and `textkit-project/acceptance/` → '
     'each test file does `import textkit` at module level, which loads `textkit-project/textkit/__init__.py` and '
     'defines the four functions → each test calls one or more of the four functions and asserts the return value '
     'with a plain `assert` → pytest reports pass/fail and writes JUnit XML. No fixtures, no setup, no teardown, no '
     'I/O, no randomness: every test is independent and deterministic.',
     'domain_model',
     'The domain is pure text transformation: every function takes a `str` (and `truncate` also an `int` and an '
     'optional `str`) as input and returns a computed `str` or `int`. Two calls with the same arguments always return '
     'equal results. There is no module-level mutable state and no side effect of any kind.'),
    ('prints nothing', 'interface_design',
     'Empty input (UX-7): an empty file or empty standard input is an ordinary result, not an error. Counts mode '
     'prints `words: 0`, `lines: 0`, `characters: 0`; `--top N` mode prints nothing (or `{"top": []}` with `--json`); '
     'exit status is 0.',
     'component_boundaries',
     'wordstats/cli.py — all wiring: argparse construction (build_parser), reading the named file or standard input '
     'as UTF-8, choosing the output mode, formatting via format_counts / format_top / format_json_counts / '
     'format_json_top, writing results to stdout, writing errors to stderr, and returning the process exit status from '
     'main(argv). It imports stats.py; nothing imports it except __main__.py and unit tests. Importing cli.py runs no '
     'I/O and prints nothing.'),
    ('runtime dependency', 'configuration',
     'CFG-5 Runtime dependency: Python 3 (version 3.12.16 present in the environment; no version pin in product code '
     '— the tool uses only standard-library modules that are stable across Python 3.x versions). No third-party '
     'runtime dependencies.',
     'library_usage',
     'pytest 9.2.0 (2026-10-27) — test-only development dependency, declared in requirements-dev.txt and installed '
     'into the project .venv; never a runtime dependency of the product. Invocations as fixed by the setup: '
     '`.venv/bin/python -m pytest tests -q --junitxml=test-results/unit.xml`.'),
]


@pytest.mark.parametrize("subject, section, statement, other, their", CAPTURED,
                         ids=[f"{pair[0]}-{pair[3]}" for pair in CAPTURED])
def test_statements_about_different_aspects_of_one_subject_are_not_paired(subject, section, statement, other, their):
    assert cross.opposite_statements({section: [statement]}, {other: [their]}) == []
    assert cross.opposite_statements({other: [their]}, {section: [statement]}) == []


@pytest.mark.parametrize("statement, subject", [
    ("Shutdown: there is no graceful shutdown; the process exits at once on SIGTERM.", "graceful shutdown"),
    ("The service has no rate-limiting.", "rate limiting"),
    ("The service does not support a dark mode.", "dark mode"),
    ("There is no rate-limiting, and no caching.", "rate limiting"),
])
def test_a_denial_of_the_subject_itself_is_still_a_denial(statement, subject):
    assert cross.denies(statement, subject)


def test_a_denial_of_the_subject_itself_is_still_paired_with_its_statement():
    pairs = cross.opposite_statements(
        {"deployment": ["Shutdown: there is no graceful shutdown; the process exits at once on SIGTERM."]},
        {"reliability_and_observability": [
            "Graceful shutdown: the product relies on the framework's default graceful shutdown via SIGTERM."]})
    assert [pair[0] for pair in pairs] == ["graceful shutdown"]
