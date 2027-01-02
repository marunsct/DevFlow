"""Which files of the suite's folder run as tests: those that declare tests, and what those import (LF.2479).

The suite's folder may also hold what its runner starts beside the tests. Measured on one run: a check that no test reads
the port, which only the server is given, read the suite's own server script, which is right to read it; the finding sent
a locked suite back to its writers twice, an hour, while the product's real failures waited. The writers could not act on
it, and the QA lead said at each reading that it did not hold.
"""
from __future__ import annotations

import logging
import re
from collections.abc import Callable, Sequence
from pathlib import Path

logger = logging.getLogger(__name__)

_A_QUOTED_TEXT = re.compile(r"""(['"`])((?:(?!\1)[^\\\n]|\\.)*)\1""")
#: A runner's configuration, by the word every one of them has in its name.
_A_CONFIGURATION = re.compile(r"(?:^|[.\-_])config\b|\bconfig\.", re.I)


def _started_by_a_configuration(path: Path, base: Path) -> bool:
    """Whether a configuration file in a folder above `path`, up to `base`, names it inside a quoted command."""
    above = [folder for folder in path.parents if folder == base or base in folder.parents]
    for config in (found for folder in above for found in sorted(folder.iterdir())):
        if not config.is_file() or not _A_CONFIGURATION.search(config.name) or config.stat().st_size > 200_000:
            continue
        for _, quoted in _A_QUOTED_TEXT.findall(config.read_text(encoding="utf-8", errors="replace")):
            words = quoted.split()
            if len(words) > 1 and any(Path(word).name == path.name for word in words[1:]):
                return True
    return False


def files_tests_run(root: str | Path, files: Sequence[Path], declares_a_test: Callable[[str], bool],
                    imports: Callable[[Path, Sequence[str]], Sequence[str]]) -> list[Path]:
    """Of the suite's `files`, those that declare a test and those they import, in the order given; a file a
    configuration starts as a program is one only when it declares a test. `imports(root, paths)` gives the
    workspace files some import. Every file when this cannot be read. Never raises."""
    try:
        base = Path(root)
        by_name = {path.relative_to(base).as_posix(): path for path in files}
        running = [name for name, path in by_name.items()
                   if declares_a_test(path.read_text(encoding="utf-8", errors="replace"))]
        if not running:
            return list(files)
        declared, reached = set(running), set(running)
        while running:
            running = [name for name in imports(base, running) if name in by_name and name not in reached]
            reached.update(running)
        return [path for name, path in by_name.items()
                if name in declared or (name in reached and not _started_by_a_configuration(path, base))]
    except Exception:  # noqa: BLE001 - every file is read, as before
        logger.debug("Could not tell which suite files the tests run", exc_info=True)
        return list(files)


__all__ = ["files_tests_run"]
