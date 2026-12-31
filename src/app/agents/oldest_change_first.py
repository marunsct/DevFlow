"""A stage's memory puts what changed last at its end, and what the request chose after that (LF.2457, LF.2458).

A server's prompt cache reuses a request's opening up to the first character that differs. The memory's blocks came in
the order they were chosen in: the files a request names first, a changed file in its place among the unchanged ones,
the specification's sections a defect points at before all of the code. Replayed on a workspace of twelve services,
sixteen whole-file rewrites of eight defects shared 6% of their characters with an earlier request, and a lead's
re-plan past the memory's room 32% of its memory with the visit before it, though nearly every block was the same.

The blocks are chosen, and the budget spent, exactly as before; then they are placed:

- the files held whole first, by when their text last changed (`project_memory.changed_when`), oldest first, and those
  of one age in the memory's own order with no request in it. A file that changes moves to the end once, so a change
  costs what stood after the file, and the next change of the same file costs almost nothing;
- then what the request chose, in the order it had: a document's digest, the outline of the files not held whole,
  the lines around a failure, definitions, ranges, a review's numbered files.

Documents and code share one order by age, documents ahead of code of the same age. Measured on a simulated run of four
sprints, a lead's memory shared 43% with an earlier one so and 29% with every document ahead of every code file: the
sprint plan is written again at each re-plan, and ahead of the code it changed everything behind it. For a fixer the
documents held whole stay ahead of the code, as its memory says they do (`stable_memory_order.SAID`).

No switch of its own: `STABLE_MEMORY_ORDER` places a fixer's memory and a rewrite's, `CANONICAL_MEMORY` every other
stage's.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence


def _a_document(block: str) -> bool:
    return block.startswith("=== docs/")


def placed(blocks: Sequence[str], whole: Mapping[str, str], age: Mapping[str, tuple[int, int]], *,
           for_a_fixer: bool = False, sliced: bool = False, outline: str = "") -> list[str]:
    """`blocks`, each once, in the order the module gives; as they are when a file's age is not known.

    `whole`: {block: path} for the files held whole; every other block is one the request chose. `age`: {path: (when its
    text last changed, its place in the memory's own order)}. `sliced`: only the code the request points at is held
    whole (`memory_slices`), so that code is the request's choice too, and it comes after the documents' digests and
    `outline`, most of which every such request shares.
    """
    if any(path not in age for path in whole.values()):
        return list(blocks)

    def place(block: str) -> tuple[bool, tuple[int, int]]:
        return for_a_fixer and not _a_document(block), age[whole[block]]

    held = sorted((block for block in blocks if block in whole), key=place)
    chosen = [block for block in blocks if block not in whole]
    if not sliced:
        return held + chosen
    documents = [block for block in held if _a_document(block)]
    of_no_code_file = [block for block in chosen if _a_document(block) or block == outline]
    return [*documents, *of_no_code_file, *(block for block in held if block not in documents),
            *(block for block in chosen if block not in of_no_code_file)]


__all__ = ["placed"]
