"""A class a start failure names by its qualified name is the product file the rewrite is offered (LF.1743).

Measured on a Spring Boot service that did not start through six fix rounds: its output said the bean name
`healthController` of `[app.notes_api.controller.HealthController]` clashed with `[app.notes_api.HealthController]`;
the one file a stack frame named was the entry point, the language service's finding named a unit test, and no rewrite
was given either class's file. The output below is the run's own start output, cut.
"""
from __future__ import annotations

from types import SimpleNamespace

from app.graph import localised_fix
from app.graph.rewritten_fixes import files_to_fix

JAVA = "notes-api/src/main/java/app/notes_api"
FILES = (
    f"{JAVA}/Application.java", f"{JAVA}/HealthController.java", f"{JAVA}/controller/HealthController.java",
    f"{JAVA}/controller/NoteController.java", f"{JAVA}/service/NoteService.java",
    f"{JAVA}/config/DataSourceConfig.java", "notes-api/pom.xml",
    "notes-api/src/test/java/app/notes_api/NoteControllerTest.java",
)

START_OUTPUT = """The product did not start for the acceptance suite: no test could reach it. Its output:
[WebServer] 2026-11-27T10:42:16.339Z ERROR 30 --- [           main] o.s.boot.SpringApplication               : Application run failed
[WebServer]
[WebServer] org.springframework.beans.factory.BeanDefinitionStoreException: Failed to parse configuration class [app.notes_api.Application]
...
[WebServer] \tat app.notes_api.Application.main(Application.java:13) ~[!/:0.1.0]
[WebServer] \tat org.springframework.boot.loader.launch.Launcher.launch(Launcher.java:91) ~[app.jar:0.1.0]
[WebServer] Caused by: org.springframework.context.annotation.ConflictingBeanDefinitionException: Annotation-specified bean name 'healthController' for bean class [app.notes_api.controller.HealthController] conflicts with existing, non-compatible bean definition of same name and class [app.notes_api.HealthController]
[WebServer] \tat org.springframework.context.annotation.ConfigurationClassParser.processConfigurationClass(ConfigurationClassParser.java:246) ~[spring-context-6.1.6.jar!/:6.1.6]

Also found while the product does not build or start:
- [language service] notes-api/src/test/java/app/notes_api/NoteControllerTest.java line 25: package org.springframework.test.context.bean.override.mockito does not exist
"""


def _project(tmp_path):
    for name in FILES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("class X {}\n")
    return tmp_path


def _the_start_defect(output=START_OUTPUT):
    return SimpleNamespace(description="The product does not start for the acceptance suite, so no test can reach it.",
                           affected_files=[], actual_behavior=output, reproduction_steps="")


def test_the_classes_whose_bean_names_clash_are_offered_to_the_rewrite(tmp_path):
    root = _project(tmp_path)

    found = files_to_fix(_the_start_defect(), START_OUTPUT, root, lambda _: True)

    assert f"{JAVA}/controller/HealthController.java" in found
    assert f"{JAVA}/HealthController.java" in found
    assert found[0] == f"{JAVA}/Application.java", "the entry point it names first is still first"


def test_a_constructor_a_start_failure_names_is_its_class_s_file(tmp_path):
    root = _project(tmp_path)
    output = ("APPLICATION FAILED TO START\n\nDescription:\n\nParameter 0 of constructor in "
              "app.notes_api.service.NoteService required a bean named 'entityManagerFactory' that could not be found.")

    assert files_to_fix(_the_start_defect(output), output, root, lambda _: True) == [f"{JAVA}/service/NoteService.java"]


def test_a_compiled_class_s_path_is_its_source_file(tmp_path):
    root = _project(tmp_path)
    output = ("Error creating bean with name 'dataSource' defined in class path resource "
              "[app/notes_api/config/DataSourceConfig.class]: Failed to instantiate")

    assert files_to_fix(_the_start_defect(output), output, root, lambda _: True) == [f"{JAVA}/config/DataSourceConfig.java"]


def test_the_fixer_s_localisation_from_the_trace_names_the_classes_too(tmp_path):
    root = _project(tmp_path)

    found = localised_fix.where(root, START_OUTPUT)

    assert found.how.startswith("trace")
    assert {f"{JAVA}/controller/HealthController.java", f"{JAVA}/HealthController.java"} <= set(found.found)


def test_a_namespace_whose_root_is_no_folder_still_names_its_file():
    code = ["api/Services/NoteService.cs", "api/Program.cs"]
    text = "Unhandled exception. System.InvalidOperationException at NotesApi.Services.NoteService.Create(String title)"

    assert localised_fix.sources_named_in(text, code) == ["api/Services/NoteService.cs"]


def test_names_that_end_no_file_name_nothing():
    code = ["notes/store.py", "notes/app.py"]
    text = ("TypeError: this.store.getAll is not a function at o.s.boot.SpringApplication.run; see e.g. "
            "spring-context-6.1.6.jar and Application.java")

    assert localised_fix.sources_named_in(text, code) == []


def test_a_python_module_named_by_its_dotted_name_is_its_file():
    code = ["app/models.py", "app/main.py"]
    text = "ImportError: cannot import name 'Note' from 'app.models' (unknown location)"

    assert localised_fix.sources_named_in(text, code) == ["app/models.py"]
