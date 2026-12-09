"""Render `docs/technical_specification.md` from the architect's decision.

The architect used to produce the specification twice: once as Markdown
written to disk, and once as the structured response the pipeline routes on.
The two were generated separately from the same understanding, and nothing
reconciled them - the same shape that let a 1 KB `docs/spec.md` sit beside a
51 KB `docs/technical_specification.md` on one run, with the reviewer
reading whichever it found first.

The cost is not only divergence. A full specification is roughly 40 KB of
prose; asking for it twice doubles the most expensive generation in the
pipeline. Measured on one run, the architect wrote the document, then
reported in prose - "The technical specification has been written to
`docs/technical_specification.md`" - on three fresh conversations in a row,
each ending in a ~100,000 character message. It had spent itself on the
document and treated the schema as redundant, which from its side it was.

So the structured response is now the only thing it produces, and the document
is rendered from it. The schema's twelve fields are the document's sections, so
this is a formatting step rather than a translation.
"""

from __future__ import annotations

import re
from typing import Any

#: Schema field -> heading, in the order a reader expects them.
_SECTIONS: tuple[tuple[str, str], ...] = (
    ("product_scope", "Product Scope"),
    ("component_boundaries", "Component Boundaries"),
    ("domain_model", "Domain Model"),
    ("api_and_event_contracts", "API and Event Contracts"),
    ("data_flows", "Data Flows"),
    ("security_and_privacy", "Security and Privacy"),
    ("reliability_and_observability", "Reliability and Observability"),
    ("testing", "Testing"),
    ("deployment", "Deployment"),
    ("acceptance_criteria", "Acceptance Criteria"),
    ("interface_design", "Interface Design"),
    ("interface_contract", "Interface Contract"),
    ("file_plan", "File Plan"),
    ("function_contracts", "Function Contracts"),
    ("data_contracts", "Data Contracts"),
    ("error_catalogue", "Error Catalogue"),
    ("implementation_order", "Implementation Order"),
    ("test_cases", "Test Cases"),
    ("configuration", "Configuration"),
    ("library_usage", "Library Usage"),
    ("specialist_advice_decisions", "Specialist Advice and Decisions"),
    ("open_questions", "Open Questions"),
)

#: ADR field -> label. `title` becomes the heading, so it is not listed.
_ADR_FIELDS: tuple[tuple[str, str], ...] = (
    ("context", "Context"),
    ("alternatives", "Alternatives"),
    ("decision", "Decision"),
    ("rationale", "Rationale"),
    ("trade_offs", "Trade-offs"),
    ("consequences", "Consequences"),
    ("validation_evidence", "Validation evidence"),
)


def _as_lines(value: Any) -> list[str]:
    """One section's content as Markdown lines.

    Delegates to the general renderer so both share one behaviour - in
    particular the unpacking of JSON a model has put into a prose field, which
    `product_scope` arrived as on one run.
    """
    from app.agents.artifact_document import _value_lines

    return _value_lines(value)


def render_specification(specification: Any, product_name: str = "") -> str:
    """The Markdown a person reads, built from the decision the pipeline routes on.

    Laid out by `app/doc_templates/templates/technical_specification.md.j2`. An
    empty required section says so rather than vanishing: it is something a
    reviewer should see, not something to hide.
    """
    from app.doc_templates import render_document

    return render_document("technical_specification", o=specification, product_name=product_name)


#: A model's tool-call markup in the tag form, which a server's parser can leave inside a field's text.
_TAG_FORM = re.compile(r"</?function(?:=[\w.-]+)?>|</?parameter(?:=[\w-]+)?>|^\s*function=[\w.-]+>", re.M)
#: What a rendered section's body may hold and still say nothing.
_SAYS_NOTHING = re.compile(r"^[\s​‌‍﻿`*_\-]*$")


def _sections_of(rendered: str) -> list[tuple[str, str]]:
    """(heading, body) of each `## ` section of a rendered document, in order."""
    found: list[tuple[str, str]] = []
    heading, body = "", []
    for line in str(rendered or "").splitlines():
        if line.startswith("## "):
            if heading:
                found.append((heading, "\n".join(body)))
            heading, body = line[3:].strip(), []
        elif heading:
            body.append(line)
    if heading:
        found.append((heading, "\n".join(body)))
    return found


def hollow_sections(rendered: str, required: tuple[str, ...] | list[str] = ()) -> list[str]:
    """What is wrong with the rendered specification a person and every later stage read; [] when nothing. Pure.

    A section of the `required` schema fields whose body says nothing (only the placeholder, blanks or markup), and
    any section carrying a model's tool-call markup. Measured on one medium run: the workspace's file held 349 words,
    19 headings with nothing under them and a leaked `</tool_call>` marker in its scope.
    """
    from app.agents.model_output import find_leaked_marker
    from app.doc_templates.render import NOT_SPECIFIED

    wanted = {title for field, title in _SECTIONS if field in set(required)}
    problems: list[str] = []
    for heading, body in _sections_of(rendered):
        said = "\n".join(line for line in body.splitlines() if line.strip() != NOT_SPECIFIED)
        if heading in wanted and _SAYS_NOTHING.match(_TAG_FORM.sub("", said) if said else ""):
            problems.append(f"{heading}: empty")
            continue
        found = find_leaked_marker(body)
        tag = _TAG_FORM.search(body)
        marker = found or (tag.group(0).strip() if tag else "")
        if marker:
            problems.append(f"{heading}: holds a leaked tool-call marker `{marker}`")
    return problems


__all__ = ["hollow_sections", "render_specification"]
