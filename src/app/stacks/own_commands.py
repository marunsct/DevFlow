"""The command a shipped `package.json` declares for itself (`bin`), and how to run it from the project folder.

A pack that declares its `program` says how its command is run. Where one does not, the product often says it
itself: measured across scored runs, 89 contract command lines naming the product's own command were left unchecked
though its `package.json` named both the command and the file.
"""
from __future__ import annotations

import json
from pathlib import Path


def declared(project: Path) -> tuple[tuple[str, ...], frozenset[str]]:
    """(the argv that runs the declared command, the names it goes by); empty when there is none to be sure of.

    None where the names run different files, or the file is not in the project: a line is then left unchecked.
    """
    try:
        found = json.loads((project / "package.json").read_text(encoding="utf-8"))
        bin_map = found.get("bin")
        if isinstance(bin_map, str):
            bin_map = {str(found.get("name") or "").rsplit("/", 1)[-1]: bin_map}
        files = {(project / str(target)).resolve() for target in bin_map.values()}
        if len(files) != 1:
            return (), frozenset()
        file = files.pop()
        if not file.is_file():
            return (), frozenset()
        relative = file.relative_to(project.resolve()).as_posix()
    except (OSError, ValueError, AttributeError):  # no manifest, no `bin` map, or a file outside the project
        return (), frozenset()
    return ("node", relative), frozenset(str(name) for name in bin_map if str(name).strip())


__all__ = ["declared"]
