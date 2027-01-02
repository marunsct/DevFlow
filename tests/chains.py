"""A brief too large for three parts, and its chain run through the real runner, run store and seeding: a part's build is
stood in for by writing its files and the suite's measurement of them, the worker that would run it by a list.
"""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from app.acceptance import junit, suite
from app.acceptance.criteria import number
from app.documents import DocumentContent, read_document
from app.graph import chained_parts, run_fit
from app.tools.version_control import commit_all, initialise_repository
from chained_briefs import answering, reply

AREAS = ["orders", "parcels", "drivers", "routes", "invoices"]


def part_text(area: str) -> str:
    """One area's part of the brief: 13 criteria, the last its interface line."""
    lines = "\n".join(f"- The {area} ledger keeps rule {n} of {area}" for n in range(1, 13))
    return (f"The {area} of a delivery company, as a JSON service.\n\n## Requirements\n{lines}\n\n## Interface\n"
            f"- `GET /{area}` answers 200 with the {area}")


def whole_brief(areas: list[str] = AREAS) -> str:
    return "# Deliveries\n\n" + "\n\n".join(part_text(area) for area in areas) + "\n"


def cut_of(areas: list[str] = AREAS) -> str:
    """The model's reply cutting the brief into one part an area."""
    return reply([{"title": area.title(), "text": part_text(area), "freezes": f"GET /{area}" if area != areas[-1] else ""}
                  for area in areas])


class Chain:
    """A chain's runs. `run` is the one being built; each ending is the runner's own."""

    def __init__(self, runner, tmp_path: Path, areas: list[str] = AREAS) -> None:
        self.runner, self.areas = runner, areas
        root = tmp_path / "first"
        root.mkdir()
        initialise_repository(root)
        brief = tmp_path / "brief.md"
        brief.write_text(whole_brief(areas))
        record = runner.register_run(run_id="run-first", thread_id="thread-first", document_names=["brief.md"],
                                     document_paths=[str(brief)], owner="alice", tenant_id="acme", auto_approve=True)
        record.status, record.repo_root = "running", str(root)
        runner.run_store.save(record)
        document = DocumentContent(source_path="b.md", source_type="markdown", text=whole_brief(areas), truncated=False)
        self.run = record
        self.state = self._at_intake(document, answering(cut_of(areas)))

    def _at_intake(self, document: DocumentContent, ask) -> dict:
        state = {"document": document, "repository": SimpleNamespace(root_path=self.run.repo_root),
                 "fit": run_fit.at_the_start(document.text)}
        return {**state, **chained_parts.at_intake(state, None, run_id=self.run.run_id, root=self.root, ask=ask)}

    @property
    def root(self) -> Path:
        return Path(self.run.repo_root)

    @property
    def brief(self) -> str:
        return self.state["document"].text

    @property
    def plan(self) -> list[dict]:
        return chained_parts.read(self.root)["parts"]

    def measured(self, failing: tuple[str, ...] = (), deferred: dict[str, str] | None = None) -> suite.AcceptanceResult:
        """This run's product and suite written, and the suite's last run: every test passes but one whose title
        ends with a name of `failing`; a criterion whose text holds a key of `deferred` is deferred for its reason."""
        root, area = self.root, self.areas[self.state["chained_parts"]["this_part"]]
        (root / ".project-directory").write_text("deliveries\n")
        folder = root / "deliveries" / "acceptance"
        folder.mkdir(parents=True, exist_ok=True)
        criteria = number(self.brief)
        (folder / f"{area}.spec.js").write_text(
            "".join(f"test('[{c.id}] {c.text}', () => {{}});\n" for c in criteria))
        suite.save_criteria(root, criteria, {c.id: why for c in criteria for key, why in (deferred or {}).items()
                                            if key in c.text})
        suite.lock(root)
        names = [name for _, name in suite.declared_tests(root)]
        tests = [junit.TestResult(name=name, outcome="failed" if name.endswith(failing) and failing else "passed")
                 for name in names]
        result = suite._judged(root, suite.AcceptanceResult(
            ran=True, command="npm test", report=junit.Report(found=True, tests=tests)), True)
        commit_all(root, f"The {area}")
        return result

    async def ends(self, stage: str = "complete", gaps: list[str] | None = None, error: str | None = None) -> None:
        await self.runner._handle_state(self.run, SimpleNamespace(invoke=lambda *_: None),
                                        {**self.state, "stage": stage, "completion_gaps": gaps or [], "error": error}, {})

    def next(self, dispatched: list[dict]) -> None:
        """Go on to the run the harness dispatched last, through its own intake."""
        assert dispatched and dispatched[-1]["run_id"] != self.run.run_id, "no run was started after this one ended"
        self.run = self.runner.run_store.load(dispatched[-1]["run_id"])
        self.state = self._at_intake(read_document(self.run.document_paths), None)
