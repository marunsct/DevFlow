"""A typed pack's type check runs once the work orders are done, and a part that does not fit names both its files.

Measured on a medium browser product: the shell handed the sign-in screen `onSignedIn` while the screen called
`onAuthenticated`. The page's build drops types unread, no pack of a page declared a type check, three page tests failed
at every round, and the screen was rewritten four times by fixers never shown the shell.
"""
from __future__ import annotations

import re
import subprocess
from types import SimpleNamespace

import pytest

from app.agents.technical_lead import MilestonePlanOutput, SpecialistTask
from app.graph import built_before_testing, engineering
from app.stacks import contract, pack_named, type_check
from app.stacks.packs import ALL_PACKS

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

SHELL = """import { SignIn } from './SignIn';

export function App() {
  return (
    <SignIn
      onSignedIn={() => {}}
    />
  );
}
"""
SCREEN = """interface SignInProps {
  onAuthenticated: (token: string) => void;
}
export function SignIn({ onAuthenticated }: SignInProps) { return null; }
"""
DOES_NOT_FIT = """src/App.tsx(6,7): error TS2322: Type '{ onSignedIn: () => void; }' is not assignable to type 'IntrinsicAttributes & SignInProps'.
  Property 'onSignedIn' does not exist on type 'IntrinsicAttributes & SignInProps'.
"""
ONLY_OPINIONS = """src/App.tsx(3,1): error TS7006: Parameter 'c' implicitly has an 'any' type.
src/App.tsx(4,1): error TS18047: 'box' is possibly 'null'.
src/App.tsx(5,9): error TS2345: Argument of type 'string | null' is not assignable to parameter of type 'string'.
  Type 'null' is not assignable to type 'string'.
src/App.tsx(6,9): error TS2339: Property 'value' does not exist on type 'EventTarget'.
tests/client/App.test.tsx(9,9): error TS2304: Cannot find name 'vi'.
"""


@pytest.fixture()
def product(tmp_path):
    contract.write(tmp_path, pack_named("fullstack-react-express"), "shop", "Shop")
    source = tmp_path / "shop" / "src"
    source.mkdir(parents=True)
    (source / "App.tsx").write_text(SHELL)
    (source / "SignIn.tsx").write_text(SCREEN)
    for command in (["init", "-q"], ["config", "user.name", "t"], ["config", "user.email", "t@t"],
                    ["commit", "-q", "--allow-empty", "-m", "start"], ["add", "-A"], ["commit", "-qm", "the batch"]):
        subprocess.run(["git", *command], cwd=tmp_path, check=True)
    return tmp_path


def the_checker_says(monkeypatch, output: str) -> list[list[str]]:
    """The sandbox (an edge) runs the command and prints `output`."""
    ran: list[list[str]] = []

    def execute(argv, **_):
        ran.append(list(argv))
        return {"returncode": 2 if output else 0, "stdout": output, "stderr": ""}

    monkeypatch.setattr("app.tools.sandbox.SandboxExecutor.execute", execute)
    return ran


def a_state(root, files=("shop/src/App.tsx", "shop/src/SignIn.tsx")):
    orders = [SpecialistTask(specialist_role="ui_ux", task_description=f"Build {name}", acceptance_criteria=[],
                             files=[name]) for name in files]
    orders.append(SpecialistTask(specialist_role="testing", task_description="Unit tests", acceptance_criteria=[],
                                 files=["shop/tests/client/App.test.tsx"]))
    return {
        "repository": SimpleNamespace(root_path=str(root)),
        "milestone_plan": MilestonePlanOutput(selected_sprint_goal="s", delegated_tasks=orders),
        "specialist_outputs": {f"specialist_ui_ux_{i}": object() for i in range(len(files))},
    }


def test_every_pack_whose_code_is_typed_declares_its_type_check():
    typed = {pack.name for pack in ALL_PACKS if "tsconfig.json" in pack.files}

    assert typed and {pack.name for pack in ALL_PACKS if pack.typecheck and pack.type_errors} == typed


def test_the_builder_of_the_file_with_the_error_is_shown_what_the_other_file_declares(product, monkeypatch):
    the_checker_says(monkeypatch, DOES_NOT_FIT)

    update = built_before_testing.before_the_testing_work_order(a_state(product), "specialist_testing_2")

    (stage, note), = update["unfinished_orders"].items()
    assert stage == "specialist_ui_ux_0"
    assert "`shop/src/App.tsx` line 6" in note and "'onSignedIn' does not exist" in note
    assert "`shop/src/SignIn.tsx`" in note and "onAuthenticated: (token: string) => void" in note
    assert "change yours to fit the other" in note


def test_a_file_of_this_plan_that_an_earlier_sprint_s_file_does_not_fit_goes_to_its_builder(product, monkeypatch):
    the_checker_says(monkeypatch, DOES_NOT_FIT)

    update = built_before_testing.before_the_testing_work_order(
        a_state(product, files=("shop/src/SignIn.tsx",)), "specialist_testing_1")

    assert list(update["unfinished_orders"]) == ["specialist_ui_ux_0"]


def test_the_gate_raises_one_defect_that_names_both_files(product, monkeypatch):
    the_checker_says(monkeypatch, DOES_NOT_FIT)

    defects = engineering.underlined_in_the_batch(a_state(product), str(product), "HEAD~1")
    unfitting = [d for d in defects if d.affected_files == ["shop/src/App.tsx", "shop/src/SignIn.tsx"]]

    assert len(unfitting) == 1
    assert "onAuthenticated" in unfitting[0].expected_behavior


def test_the_defect_stands_until_the_type_check_is_clean(product, monkeypatch):
    the_checker_says(monkeypatch, DOES_NOT_FIT)
    said = type_check.description(type_check.seams(product)[0])
    assert engineering.still_underlined(str(product), said) is True
    assert engineering.no_longer_underlined(str(product), said) == ""

    (product / "shop" / "src" / "App.tsx").write_text(SHELL.replace("onSignedIn", "onAuthenticated"))
    the_checker_says(monkeypatch, "")

    assert engineering.still_underlined(str(product), said) is False
    assert engineering.no_longer_underlined(str(product), said)


def test_the_defect_stands_when_its_message_holds_the_mark_its_errors_are_joined_with(product, monkeypatch):
    """A union type is written `string | undefined`: cut there, the defect was closed with nothing changed."""
    the_checker_says(monkeypatch, DOES_NOT_FIT.replace("{ onSignedIn: () => void; }", "{ onSignedIn: string | undefined; }"))
    said = type_check.description(type_check.seams(product)[0])

    assert "string | undefined" in said
    assert type_check.still_raised(product, said) is True


def test_a_type_s_opinion_and_a_test_s_own_error_send_nobody_back(product, monkeypatch):
    the_checker_says(monkeypatch, ONLY_OPINIONS)

    assert built_before_testing.before_the_testing_work_order(a_state(product), "specialist_testing_2") is None


def test_an_unchanged_product_is_checked_once(product, monkeypatch):
    ran = the_checker_says(monkeypatch, DOES_NOT_FIT)

    assert type_check.faults(product) == type_check.faults(product) != []
    assert len(ran) == 1


def test_a_checker_that_could_not_start_is_asked_again(product, monkeypatch):
    the_checker_says(monkeypatch, "could not determine executable to run")
    assert type_check.faults(product) == []
    the_checker_says(monkeypatch, DOES_NOT_FIT)

    assert len(type_check.faults(product)) == 1


@pytest.mark.parametrize("printed, file, line", [
    ('1700000000000 ERROR_LINE', None, None),
    ('1700000000000 {"type":"ERROR","filename":"src/App.svelte","start":{"line":4,"character":2},'
     '"message":"Object literal may only specify known properties, and \'onSignedIn\' does not exist in type \'Props\'.",'
     '"code":2353,"source":"ts"}', "src/App.svelte", 5),
    ("src/app/app.html:12:5 - error NG8002: Can't bind to 'item' since it isn't a known property of 'app-row'.",
     "src/app/app.html", 12),
])
def test_each_checker_s_way_of_printing_an_error_is_read(printed, file, line):
    read = [(f, at) for f, at, _, _ in pack_named("browser-svelte").type_errors(printed)]

    assert read == ([(file, line)] if file else [])


def test_what_builders_and_fixers_are_told_uses_no_word_of_one_kind_of_product(product, monkeypatch):
    the_checker_says(monkeypatch, DOES_NOT_FIT)
    defect = [d for d in engineering.underlined_in_the_batch(a_state(product), str(product), "HEAD~1")
              if type_check.DO_NOT_FIT in d.description][0]
    note = built_before_testing.the_note([type_check.as_line(product, type_check.faults(product)[0])])

    for text in (defect.description, defect.expected_behavior, defect.reproduction_steps, note):
        assert not BANNED.search(text)
