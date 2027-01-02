"""What a release adds so someone who did not write the product can run and ship it.

A software company does not hand over a working tree and stop. It hands over
something another engineer can test and deploy without asking how: a CI
pipeline, and for a service, a container definition.

Both come from the stack pack, because the pack is the one place that knows
how this product installs, starts and is tested - and the CI pipeline runs
exactly the commands the harness ran, through `StackPack.commands`, so it
cannot describe a build nobody has seen pass. The generators this replaces
(`app/deploy`, removed) kept a second model of every stack beside the packs,
with its own guesses at entry points and test commands, and were never wired
in (ADR-0004 supersedes ADR-0003).

Written at the release stage, once the suite passes: never over a file the
product already has - a team that wrote its own pipeline or container keeps
it - and committed, so the release names exactly what it added. Nothing here
can build a container (the sandbox has no container runtime), and the release
record says so rather than implying it was proven.
"""

from __future__ import annotations

import json
import logging
import shlex
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from app.stacks import StackPack
from app.stacks import contract

logger = logging.getLogger(__name__)

#: Where the CI workflow lands, relative to the workspace root: the root of the
#: repository the product is delivered in.
CI_WORKFLOW = ".github/workflows/{project}.yml"

#: How the release's notes on the locked tests a dispute ruled wrong open (`ReleaseFiles.ci_notes`).
LEFT_OUT_OF_CI = "The CI file leaves out the locked test(s) a dispute ruled wrong:"
STILL_RUN_IN_CI = "The CI file still runs the locked test(s) a dispute ruled wrong:"


def _run(command: str, indent: str = "      ") -> str:
    # JSON strings are YAML double-quoted scalars, so no command can break the file.
    return f"{indent}- run: {json.dumps(command)}"


def the_acceptance_steps(pack: StackPack, command: list[str],
                         ruled_wrong: Mapping[str, str]) -> tuple[list[str], list[str]]:
    """(the CI lines that run the acceptance suite, the names of the tests they leave out).

    A locked test a dispute ruled wrong (`suite.tests_ruled_wrong`, name -> its criterion) fails on any product, so the
    CI file leaves it out by name, with a comment saying why, where the pack's runner can be asked to; else the suite
    runs whole, as before.
    """
    names = sorted(ruled_wrong)
    exclude = getattr(pack, "acceptance_exclusion", None)
    narrowed = exclude(command, names) if names and exclude else None
    if narrowed is None:
        return [_run(shlex.join(command))], []
    comments = [f"      # Left out: the locked test {json.dumps(name)} ({ruled_wrong[name]}) cannot pass whatever is "
                "built; a dispute ruled the test wrong, and its criterion ships deferred." for name in names]
    return [*comments, _run(shlex.join(narrowed))], names


def ci_workflow(pack: StackPack, project: str, title: str, package: str | None = None,
                ruled_wrong: Mapping[str, str] | None = None) -> str:
    """A CI pipeline that installs the product and runs its own two suites, leaving out a locked test ruled wrong."""
    commands = pack.commands(project, package)
    acceptance, _ = the_acceptance_steps(pack, list(commands["acceptance_test"]), ruled_wrong or {})
    lines = [
        f"# {title}: the commands the harness ran, run on every push.",
        f"name: {json.dumps(f'{title or project} CI')}",
        "on:",
        "  push:",
        "  pull_request:",
        "jobs:",
        "  test:",
        "    runs-on: ubuntu-latest",
        "    defaults:",
        "      run:",
        f"        working-directory: {json.dumps(project)}",
        "    steps:",
        "      - uses: actions/checkout@v4",
        *[step.rstrip("\n") for step in pack.ci_setup],
        *[_run(shlex.join(argv)) for argv in commands["install"]],
        *[_run(command) for command in pack.ci_prepare],
        _run(shlex.join(commands["unit_test"])),
        *acceptance,
    ]
    # The dependency audit runs here, where its advisory database can be
    # reached (plan PN.1, off until measured).
    from app.stacks import release_audits

    if release_audits.enabled() and release_audits.audit_command(pack):
        from app.switches import switch_fired

        switch_fired("RELEASE_AUDITS", "the pack's audit command written into the release check")
        lines.append(_run(release_audits.audit_command(pack)))
    return "\n".join(lines) + "\n"


def files_for(pack: StackPack, project: str, title: str, package: str | None = None,
              ruled_wrong: Mapping[str, str] | None = None) -> dict[str, str]:
    """Workspace-relative path -> content of everything a release of this pack adds."""
    files = {CI_WORKFLOW.format(project=project): ci_workflow(pack, project, title, package, ruled_wrong)}
    for relative, content in pack.render_release_files(project, title, package).items():
        files[f"{project}/{relative}" if project else relative] = content
    return files


@dataclass
class ReleaseFiles:
    written: list[str] = field(default_factory=list)
    kept: list[str] = field(default_factory=list)
    #: Why the handoff has no release files, when it has none it should. Said
    #: in the release record: a release that silently lacks its CI pipeline
    #: reads exactly like one that has it.
    missing: str = ""
    #: True only when no pack covers the product: it was never promised release
    #: files, and its support tier says so already (Initiative AG).
    no_pack: bool = False
    #: The manifests set to the versions the tests ran with, one note each (`measured_versions`, LF.2074).
    pinned: list[str] = field(default_factory=list)
    #: The locked tests a dispute ruled wrong, by name with their criterion: those the CI file written leaves out, and
    #: those it still runs because the pack's runner cannot be asked to leave a test out.
    ci_left_out: dict[str, str] = field(default_factory=dict)
    ci_still_runs: dict[str, str] = field(default_factory=dict)

    @property
    def ci_notes(self) -> list[str]:
        """What the release says of the locked tests ruled wrong and the CI file, one line each kind; [] for none."""
        def named(tests: dict[str, str]) -> str:
            return ", ".join(f"`{name}` ({cid})" for name, cid in sorted(tests.items()))

        notes = []
        if self.ci_left_out:
            notes.append(f"{LEFT_OUT_OF_CI} {named(self.ci_left_out)}; each cannot pass whatever is built, and its "
                         "criterion ships deferred.")
        if self.ci_still_runs:
            notes.append(f"{STILL_RUN_IN_CI} {named(self.ci_still_runs)}; its runner cannot be asked to leave a test "
                         "out, so the CI run fails on them until they are corrected or removed.")
        return notes

    @property
    def a_gap(self) -> str:
        """What the handoff lacks that its stack pack promised, or "" (Initiative BK)."""
        return self.missing if self.missing and not self.no_pack else ""

    def describe(self) -> str:
        if self.missing:
            return self.missing
        if not self.written and not self.kept:
            return " ".join(self.pinned)
        parts = list(self.pinned)
        if self.written:
            parts.append("Release files added from the stack pack: " + ", ".join(self.written) + ".")
        if self.kept:
            parts.append("The product's own " + ", ".join(self.kept) + " kept as written.")
        parts.append(
            "The CI pipeline runs the commands the harness ran; a container definition is "
            "written, not built here - the sandbox has no container runtime."
        )
        return " ".join(parts)


def write(repo_root: str | Path) -> ReleaseFiles:
    """Add the pack's release files to the workspace and commit them. Never raises."""
    outcome = ReleaseFiles()
    try:
        found = contract.the_pack(repo_root)
        # The scripts the README runs by their path, runnable as it runs them: the last change to the product before
        # the stranger replay starts it from that README, and one no stage can make (LF.2209).
        from app.acceptance.stranger_replay import make_runnable_what_the_readme_runs

        record = found[1] if found else (contract.read(repo_root) or {})
        made_runnable = make_runnable_what_the_readme_runs(repo_root, str(record.get("project") or ""))
        if found is None or contract.found_as_it_is(found[1]):
            if made_runnable:
                from app.tools.version_control import commit_all

                commit_all(Path(repo_root), "Release: the scripts the README runs by their path made runnable")
            outcome.no_pack = True
            outcome.missing = (
                "No stack pack covers this product, so the release adds no CI pipeline or "
                "container definition: the handoff carries only what the agents wrote, and "
                "how to install, test and deploy it is not packaged."
            )
            return outcome
        pack, record = found
        project = str(record.get("project") or "")
        title = str(record.get("title") or project)
        root = Path(repo_root)
        from app.acceptance import suite

        ruled_wrong = suite.tests_ruled_wrong(root)
        workflow = CI_WORKFLOW.format(project=project)
        for relative, content in files_for(pack, project, title, record.get("package"), ruled_wrong).items():
            target = root / relative
            if target.exists():
                # Ours from an earlier release (after a change request, say)
                # is not news; anything else is the product's own and stays.
                if target.read_text(encoding="utf-8", errors="replace") != content:
                    outcome.kept.append(relative)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            outcome.written.append(relative)
            if relative == workflow and ruled_wrong:
                command = list(pack.commands(project, record.get("package"))["acceptance_test"])
                _, left_out = the_acceptance_steps(pack, command, ruled_wrong)
                outcome.ci_left_out = {name: ruled_wrong[name] for name in left_out}
                outcome.ci_still_runs = {} if left_out else dict(ruled_wrong)
        # What every install of the product takes - its README's, its container's, its CI file's - is what the tests
        # ran with, not whatever its registry publishes later (LF.2074).
        from app.stacks import measured_versions

        outcome.pinned = measured_versions.pin(root / project if project else root, pack)
        if outcome.written or outcome.pinned or made_runnable:
            from app.tools.version_control import commit_all

            commit_all(root, f"Release: CI and deployment files from the {pack.title} pack"
                       + (", and the versions the tests ran with" if outcome.pinned else ""))
    except Exception as error:  # noqa: BLE001 - a release is not held back by its packaging
        logger.warning("Could not add the release files", exc_info=True)
        outcome.missing = (
            f"Adding the release files failed ({type(error).__name__}: {str(error)[:200]}), so "
            + (f"only {', '.join(outcome.written)} were added and " if outcome.written else "")
            + "the handoff lacks the CI pipeline or container definition its stack pack provides."
        )
    return outcome


__all__ = ["CI_WORKFLOW", "LEFT_OUT_OF_CI", "STILL_RUN_IN_CI", "ReleaseFiles", "ci_workflow", "files_for",
           "the_acceptance_steps", "write"]
