"""A test project reference whose types the compiler is kept from seeing is mended, and its error given its cause
(LF.1815-LF.1817).

Measured on three C# runs: the drafted `tests/UnitTests/UnitTests.csproj` gave `Microsoft.NET.Test.Sdk` (and on two of
them `xunit` and `Microsoft.AspNetCore.Mvc.Testing`) the .NET template's `<IncludeAssets>` list, which leaves out
`compile`. The build then failed inside the SDK's own generated file - `Microsoft.NET.Test.Sdk.Program.cs(3,12): error
CS0234: The type or namespace name 'VisualStudio' does not exist in the namespace 'Microsoft'` - and every fixer misread
it: one added MSTest, one a test platform package, one removed the test packages, over three to eleven fix stages.
Reproduced in a container of the pack's image: the template builds, the list on the test SDK fails, `PrivateAssets`
alone builds, and the list on the test runner or the JUnit logger builds.
"""
from __future__ import annotations

import re

import pytest

from app.agents.technical_lead import SpecialistTask
from app.graph import drafting
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, known_causes_of

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
ASSETS = "runtime; build; native; contentfiles; analyzers; buildtransitive"
TEST_PROJECT = "notes-api/tests/UnitTests/UnitTests.csproj"


def _reference(name: str, version: str, include: str | None = ASSETS) -> str:
    listed = f"\n      <IncludeAssets>{include}</IncludeAssets>" if include else ""
    return (f'    <PackageReference Include="{name}" Version="{version}">\n'
            f"      <PrivateAssets>all</PrivateAssets>{listed}\n    </PackageReference>\n")


def _a_test_project(*references: str) -> str:
    return ('<Project Sdk="Microsoft.NET.Sdk">\n  <PropertyGroup>\n    <TargetFramework>net8.0</TargetFramework>\n'
            "  </PropertyGroup>\n  <ItemGroup>\n" + "".join(references)
            + '    <PackageReference Include="JunitXml.TestLogger" Version="6.1.0" />\n  </ItemGroup>\n'
            '  <ItemGroup>\n    <ProjectReference Include="../../src/App/App.csproj" />\n  </ItemGroup>\n</Project>\n')


def _a_csharp_project(root):
    pack = pack_named("csharp-aspnet-api")
    contract.write(root, pack, "notes-api", "Notes", None, scaffolded=True)
    for relative, text in pack.render("notes-api", "Notes", None).items():
        (root / "notes-api" / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / "notes-api" / relative).write_text(text)
    return root / TEST_PROJECT


def _sdk_reference(text: str) -> str:
    return re.search(r'<PackageReference Include="Microsoft\.NET\.Test\.Sdk".*?(?:/>|</PackageReference>)', text, re.S).group(0)


def test_the_test_sdk_s_list_without_compile_is_removed_and_the_rest_kept(tmp_path):
    project = _a_csharp_project(tmp_path)
    project.write_text(_a_test_project(
        _reference("Microsoft.NET.Test.Sdk", "17.13.0"),
        '    <PackageReference Include="MSTest.TestFramework" Version="3.0.0" />\n',
        '    <PackageReference Include="xunit" Version="2.9.3" />\n',
        _reference("xunit.runner.visualstudio", "3.0.2")))

    repairs = contract.enforce(tmp_path)

    text = project.read_text()
    sdk = _sdk_reference(text)
    assert "IncludeAssets" not in sdk and 'Version="17.13.0"' in sdk and "<PrivateAssets>all</PrivateAssets>" in sdk
    assert text.count(f"<IncludeAssets>{ASSETS}</IncludeAssets>") == 1  # the test runner's, which builds
    assert 'Include="MSTest.TestFramework"' in text
    assert any(TEST_PROJECT in line and "compile" in line for line in repairs)


@pytest.mark.parametrize("reference", [
    '    <PackageReference Include="Microsoft.NET.Test.Sdk" Version="17.12.0" IncludeAssets="runtime; build" PrivateAssets="all" />\n',
    _reference("xunit", "2.9.3"),
    _reference("Microsoft.AspNetCore.Mvc.Testing", "8.0.11"),
])
def test_a_list_without_compile_on_any_package_the_tests_compile_against_is_removed(tmp_path, reference):
    project = _a_csharp_project(tmp_path)
    project.write_text(_a_test_project(reference))

    contract.enforce(tmp_path)

    assert "IncludeAssets" not in project.read_text()


@pytest.mark.parametrize("include", ["compile; runtime; build", "all"])
def test_a_list_that_keeps_compile_is_the_stage_s_own(tmp_path, include):
    project = _a_csharp_project(tmp_path)
    written = _a_test_project(_reference("Microsoft.NET.Test.Sdk", "17.12.0", include))
    project.write_text(written)

    contract.enforce(tmp_path)

    assert project.read_text() == written


def test_a_drafted_test_project_is_mended_before_the_next_file_is_drafted(tmp_path, monkeypatch):
    project = _a_csharp_project(tmp_path)
    monkeypatch.setattr(drafting, "_draft_one", lambda *a, **k: _a_test_project(_reference("Microsoft.NET.Test.Sdk", "17.12.0")))

    def write(root, path, content):
        (tmp_path / path).write_text(content)

    drafting.draft_work_orders([SpecialistTask(specialist_role="testing", task_description="set up the unit tests",
                                               acceptance_criteria=["builds"], files=[TEST_PROJECT])],
                               object(), None, str(tmp_path), object(), write=write)

    assert "IncludeAssets" not in project.read_text()


@pytest.mark.parametrize("printed", [
    "/root/.nuget/packages/microsoft.net.test.sdk/17.12.0/build/netcoreapp3.1/Microsoft.NET.Test.Sdk.Program.cs(3,12): "
    "error CS0234: The type or namespace name 'VisualStudio' does not exist in the namespace 'Microsoft' (are you "
    "missing an assembly reference?)",
    "/root/.nuget/packages/microsoft.net.test.sdk/17.12.0/build/netcoreapp3.1/Microsoft.NET.Test.Sdk.Program.cs(3,25): "
    "error CS0234: The type or namespace name 'TestPlatform' does not exist in the namespace 'Microsoft.VisualStudio' "
    "(are you missing an assembly reference?)",
])
def test_the_test_sdk_s_build_error_is_given_its_repair(tmp_path, printed):
    _a_csharp_project(tmp_path)

    cause = known_causes_of(tmp_path, printed)

    assert KNOWN_CAUSE in cause and "IncludeAssets" in cause and "Microsoft.NET.Test.Sdk" in cause


def test_what_the_stages_are_told_names_no_banned_word(tmp_path):
    project = _a_csharp_project(tmp_path)
    project.write_text(_a_test_project(_reference("Microsoft.NET.Test.Sdk", "17.12.0")))

    told = "\n".join(contract.enforce(tmp_path)) + known_causes_of(
        tmp_path, "error CS0234: The type or namespace name 'VisualStudio' does not exist in the namespace 'Microsoft'")

    assert told and not BANNED.search(told)
