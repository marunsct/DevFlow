"""On a runner layer the setup stage writes the framework's start script; the builders own it afterwards.

Measured: the stage wrote a start script serving its own placeholder application, the specification planned another
entry, and the script was on the harness's kept list: no work order could change it. Every route answered 404 through
the started service, and the fix patched the routes into the placeholder.
"""
from app.stacks import pack_named
from app.stacks.custom_setup import read_declaration, write_runner_layer


def test_the_start_script_the_stage_wrote_for_its_framework_is_not_kept(tmp_path):
    project = tmp_path / "shop-service"
    project.mkdir()
    for name in write_runner_layer(project, pack_named("python-http-api"), "shop-service", "Shop"):
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text("x")

    declared, problem = read_declaration(project)

    assert problem == ""
    assert "start.sh" not in declared.kept_files and "start.sh" in declared.product_files
    assert {"pytest.ini", "acceptance/conftest.py"} <= set(declared.kept_files)
