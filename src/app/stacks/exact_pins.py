"""An exact pin the installer cannot resolve against another package's need is loosened by the harness (LF.1903-1905).

Measured on a Rust service: its `Cargo.toml` pinned `thiserror = "=2.0.17"` while `sqlx 0.9.1` needs `^2.0.18`. Cargo
said so - "all possible versions conflict with previously selected packages", "versions that meet the requirements
`^2.0.18` are: 2.0.21, 2.0.20, ..." - and the fixers were shown it (`contract.install_if_the_manifests_changed`), but
none changed the pin: nothing installed for about 70 minutes of fix rounds, and the start showed only the offline
sandbox's network error. A version the installer itself names as meeting the other need is a fact the harness can
write, as it already has a lock file the installer refuses written again
(`contract._a_lock_file_the_installer_cannot_trust`).

So, after an install fails, once per install:

1. each installer's own words for an exact pin that conflicts with another package's need are read, per manifest
   (`INSTALLERS`): Cargo's resolver message (LF.1903) and npm's ERESOLVE peer conflict (LF.1904);
2. the pin is set to the newest version the installer's output names that meets the other need - Cargo's listed
   versions or the release it selected, npm's peer range - newer than the pin and on its own release line (`2.0.x`,
   `0.9.x`), never a version the output does not name; the manifest is rewritten, what changed is said in the install's
   notes and the log, and the install runs again (LF.1903);
3. it is left to the fixers, as before, when the brief names that package's release, when the brief's text cannot be
   read, when no named version is on the pin's own line (a new major release is a decision, not a repair), or when the
   pin is not exact (LF.1905).

Left out, because their output names no version that meets the other need, or names it in a shape too varied to read
from one captured message: pip ("Cannot install ... conflicting dependencies" names only the other requirement),
Bundler, Composer and Maven.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, NamedTuple

logger = logging.getLogger(__name__)


class Conflict(NamedTuple):
    """One exact pin the installer could not resolve: the package, the version pinned ("" when the output does not
    say), what the other package needs as the installer wrote it, which package needs it, and each (version, spec to
    write) the output names that meets it."""

    package: str
    pinned: str
    needs: str
    by: str
    offered: tuple[tuple[str, str], ...]


class Installer(NamedTuple):
    """How one installer's manifest writes an exact pin, and how its output says one conflicts."""

    manifest: str
    #: The version an exact pin written as `spec` pins, or "" when `spec` is not an exact pin.
    exact: Callable[[str], str]
    #: Each conflict the installer's output states.
    conflicts: Callable[[str], list[Conflict]]


_A_RELEASE = r"v?(\d+)\.(\d+)\.(\d+)"


def _release(text: str) -> tuple[int, int, int] | None:
    """A plain release's numbers (`2.0.21`, `v5.4.2`); None for a pre-release or anything else."""
    found = re.fullmatch(_A_RELEASE, str(text or "").strip())
    return (int(found.group(1)), int(found.group(2)), int(found.group(3))) if found else None


def _line(numbers: tuple[int, ...]) -> tuple[int, ...]:
    """The release line a caret range keeps to, in both Cargo's and npm's reading: up to the first number that is not
    0 (`2.0.17` is on 2, `0.9.1` on 0.9, `0.0.3` on 0.0.3)."""
    for at, number in enumerate(numbers):
        if number:
            return numbers[: at + 1]
    return numbers


# --- Cargo -------------------------------------------------------------------------------------------------------

def _cargo_exact(spec: str) -> str:
    found = re.fullmatch(r"=\s*(\d+\.\d+\.\d+)", str(spec or "").strip())
    return found.group(1) if found else ""


_CARGO_FAILED = re.compile(r"failed to select a version for `([A-Za-z0-9_-]+)`")
_CARGO_MEET = re.compile(r"versions that meet the requirements `([^`]*)` (?:\(locked\) )?are: ([^\n]*)")


def _cargo_conflicts(said: str) -> list[Conflict]:
    """Cargo's "failed to select a version for `P`" blocks: the versions they list as meeting a requirement and the
    release they say was selected before, for P."""
    text = str(said or "")
    starts = [(found.start(), found.group(1)) for found in _CARGO_FAILED.finditer(text)]
    blocks: dict[str, str] = {}
    for at, (start, package) in enumerate(starts):
        end = starts[at + 1][0] if at + 1 < len(starts) else len(text)
        blocks[package] = blocks.get(package, "") + "\n" + text[start:end]
    out: list[Conflict] = []
    for package, block in blocks.items():
        named: list[tuple[str, str]] = []
        needs = ""
        for requirement, listed in _CARGO_MEET.findall(block):
            versions = [word for word in re.split(r"[,\s]+", listed) if _release(word)]
            if versions and not _cargo_exact(requirement):
                needs = needs or requirement
            named.extend((version, version) for version in versions)
        selected = re.findall(rf"previously selected package `{re.escape(package)} v(\d+\.\d+\.\d+)`", block)
        named.extend((version, version) for version in selected)
        by = re.search(r"required by package `([^`]+)`", block)
        if named:
            out.append(Conflict(package, "", needs, by.group(1) if by else "", tuple(dict.fromkeys(named))))
    return out


# --- npm ---------------------------------------------------------------------------------------------------------

def _npm_exact(spec: str) -> str:
    found = re.fullmatch(r"=?v?(\d+\.\d+\.\d+)", str(spec or "").strip())
    return found.group(1) if found else ""


_NPM_PREFIX = re.compile(r"(?m)^npm (?:error|ERR!) ?")
_NPM_FOUND = re.compile(r"(?m)^Found: (@?[^@\s]+)@(\S+)\s*$")
_NPM_PEER = re.compile(r"(?m)^Could not resolve dependency:\s*\n(?:peer|dev|optional|peerOptional|\s)*"
                       r"(@?[^@\s]+)@\"([^\"]+)\" from (\S+)")
#: One alternative of a peer range the harness can write: a caret, tilde or lower bound on a plain release.
_AN_ALTERNATIVE = re.compile(rf"(\^|~|>=)?\s*{_A_RELEASE}")


def _npm_conflicts(said: str) -> list[Conflict]:
    """npm's ERESOLVE: the package found at one release and a peer range another package needs of it."""
    text = _NPM_PREFIX.sub("", str(said or ""))
    if "ERESOLVE" not in text:
        return []
    found = {package: version for package, version in _NPM_FOUND.findall(text)}
    out: list[Conflict] = []
    for package, needs, who in _NPM_PEER.findall(text):
        if package not in found:
            continue
        offered = []
        for alternative in needs.split("||"):
            match = _AN_ALTERNATIVE.fullmatch(alternative.strip())
            if not match:
                continue
            operator = match.group(1) or ""
            version = ".".join(match.group(i) for i in (2, 3, 4))
            offered.append((version, ("^" if operator == ">=" else operator) + version))
        if offered:
            out.append(Conflict(package, found[package], needs, who, tuple(offered)))
    return out


#: Each installer whose conflict the harness repairs, by its manifest.
INSTALLERS: tuple[Installer, ...] = (
    Installer("Cargo.toml", _cargo_exact, _cargo_conflicts),
    Installer("package.json", _npm_exact, _npm_conflicts),
)


# --- what the brief names ----------------------------------------------------------------------------------------

def _the_brief_s_texts(repo_root: str | Path) -> list[str]:
    """The brief as kept for the probes and the criteria numbered from it; [] when neither is kept."""
    texts: list[str] = []
    try:
        from app.acceptance import interface_contract, suite

        kept = interface_contract.the_brief_kept(repo_root)
        if kept:
            texts.append(kept)
        texts.extend(str(c.text) for c in suite.criteria(repo_root))
    except Exception:  # noqa: BLE001 - nothing read is a brief not known
        logger.debug("Could not read the brief's text", exc_info=True)
    return [text for text in texts if text.strip()]


def the_brief_names(repo_root: str | Path, package: str, pinned: str) -> bool | None:
    """Whether the brief names a release of `package` - "thiserror 2.0", "vite@5", its pinned version beside its name,
    or a release family the scaffold set it on; None when the brief's text cannot be read."""
    from app.stacks import stack_facts
    from app.stacks.stated_releases import FACTS_KEY, asked_line

    facts = stack_facts.read(repo_root).get(FACTS_KEY) or []
    if any(isinstance(entry, dict) and entry.get("package") == package and entry.get("asked") for entry in facts):
        return True
    texts = _the_brief_s_texts(repo_root)
    if not texts:
        return None
    names = {package, package.rsplit("/", 1)[-1]}
    named = re.compile(r"(?<![\w@/.-])(?:" + "|".join(re.escape(name) for name in names) + r")(?![\w-])", re.I)
    for text in texts:
        if asked_line(text, SimpleNamespace(names=tuple(names))):
            return True
        if pinned and pinned in text and named.search(text):
            return True
    return False


# --- the repair --------------------------------------------------------------------------------------------------

def _manifests(folder: Path, name: str) -> list[Path]:
    from app.stacks.contract import _manifests_below

    found = [folder / name] if (folder / name).is_file() else []
    return found + [path for path in _manifests_below(folder) if path.name == name]


def _chosen(conflict: Conflict, pinned: str) -> tuple[str, str] | None:
    """The newest (version, spec) the output names that is newer than `pinned` and on its release line; None."""
    held = _release(pinned)
    if held is None:
        return None
    fits = [(numbers, version, spec) for version, spec in conflict.offered
            if (numbers := _release(version)) and numbers > held and _line(numbers) == _line(held)]
    if not fits:
        return None
    _numbers, version, spec = max(fits)
    return version, spec


def loosen(repo_root: str | Path, project: str, outcome: dict[str, Any]) -> list[str]:
    """For a failed install whose output says an exact pin conflicts with what another package needs: each such pin
    set to the newest version the output names that meets the need, on the pin's own line, written into the manifests
    that pin it; one line per change, for the install's notes. [] when nothing is changed. Never raises."""
    try:
        code = str(outcome.get("returncode", outcome.get("exit_code", "0")))
        if code in ("0", "None", ""):
            return []
        said = f"{outcome.get('stderr') or ''}\n{outcome.get('stdout') or ''}"
        from app.analysis.manifests import version_written, with_version

        folder = Path(repo_root) / project if project else Path(repo_root)
        notes: list[str] = []
        for installer in INSTALLERS:
            conflicts = installer.conflicts(said)
            if not conflicts:
                continue
            for path in _manifests(folder, installer.manifest):
                text = path.read_text(encoding="utf-8")
                changed = text
                for conflict in conflicts:
                    written = version_written(installer.manifest, changed, conflict.package)
                    pinned = installer.exact(written)
                    if not pinned or (conflict.pinned and conflict.pinned != pinned):
                        continue
                    chosen = _chosen(conflict, pinned)
                    if chosen is None:
                        continue
                    if the_brief_names(repo_root, conflict.package, pinned) is not False:
                        logger.info("Left `%s` %s to the fixers: the brief names its release, or cannot be read",
                                    conflict.package, written)
                        continue
                    version, spec = chosen
                    changed = with_version(installer.manifest, changed, conflict.package, spec)
                    where = str(path.relative_to(Path(repo_root))).replace("\\", "/")
                    by = f"`{conflict.by}`" if conflict.by else "another package"
                    needs = f", while {by} needs `{conflict.needs}`" if conflict.needs else f", which {by} rules out"
                    notes.append(
                        f"`{where}` pinned `{conflict.package}` at exactly {written}{needs}, and the installer could "
                        f"not resolve it. The harness set it to {spec} ({version} is the newest release the installer "
                        f"named as meeting that need on the pin's own release line) and installed again. Keep it at "
                        f"{spec} or newer: an exact pin older than what another package needs cannot be installed.")
                if changed != text:
                    path.write_text(changed, encoding="utf-8")
        for note in notes:
            logger.warning("An exact pin the installer could not resolve was loosened: %s", note[:300])
        return notes
    except Exception:  # noqa: BLE001 - the manifest as it was, and the failure said as before
        logger.warning("Could not loosen an exact pin the installer refused", exc_info=True)
        return []


__all__ = ["INSTALLERS", "Conflict", "Installer", "loosen", "the_brief_names"]
