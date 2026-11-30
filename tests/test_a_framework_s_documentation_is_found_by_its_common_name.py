"""A framework of the project's language is found under its common name and its registry name (LF.1846-LF.1850).

Measured: the principal architect of a PHP Slim service called `read_docs` four times - `Slim` with ecosystem npm,
`Slim`, `Slim Framework` and `slim/slim` - and none was answered: an unrelated npm package's README, a refusal because
Packagist's READMEs were not read, and "not a framework or package name". Across the stored transcripts every PHP run
that asked for Slim (by `Slim`, `slim` or `slim/slim`, under composer, pypi, npm or none) was answered nothing, and the
registry lookup of `Slim` said "a Composer package is named vendor/name", so the stack facts and research notes held
nothing about the framework either.
"""
from __future__ import annotations

import json
import re

import pytest

from app.tools import docs, package_registry

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)

SLIM_README = ("# Slim Framework\n\nSlim is a PHP micro-framework.\n\n## Hello World using AppFactory\n\n"
               "```php\n$app = AppFactory::create();\n$app->addRoutingMiddleware();\n"
               "$app->addErrorMiddleware(true, true, true);\n$app->get('/', fn ($req, $res) => $res);\n```\n")
#: What another registry holds under the same name: another library.
ELSEWHERE = "# slim\nA tiny template engine for the browser. Middleware routing setup routing middleware.\n"


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(docs, "_CACHE", {})
    monkeypatch.setattr(package_registry, "_CACHE", {})
    monkeypatch.setattr(package_registry, "runtime_here", lambda ecosystem: "PHP 8.3.0")
    monkeypatch.setenv("DOCS_LOOKUP_ENABLED", "true")


def _a_run_in(root, language: str):
    (root / "docs").mkdir()
    (root / "docs" / "technology_stack.md").write_text(
        f"# Technology Stack\n\n## Selected Technology Stack\n- **Language:** {language}\n- **Framework:** Slim\n",
        encoding="utf-8")
    return root


def _the_registries(asked: list[str]):
    """Every registry and GitHub at the edge: Packagist and Slim's repository as they answer, and a package named
    `slim` in npm and PyPI that is another library."""
    def fetch(url):
        asked.append(url)
        if url == "https://repo.packagist.org/p2/slim/slim.json":
            return 200, json.dumps({"packages": {"slim/slim": [{
                "version": "4.16.0", "source": {"url": "https://github.com/slimphp/Slim.git"},
                "support": {"source": "https://github.com/slimphp/Slim"}}]}}), "application/json"
        if url == "https://raw.githubusercontent.com/slimphp/Slim/HEAD/README.md":
            return 200, SLIM_README, "text/plain"
        if "npmjs.org" in url or "jsdelivr" in url or "pypi.org" in url:
            return 200, ELSEWHERE if "jsdelivr" in url else json.dumps(
                {"readme": ELSEWHERE, "info": {"description": ELSEWHERE}}), "application/json"
        return 404, "", "text/html"

    return fetch


@pytest.mark.parametrize("call", [
    {"name": "Slim", "topic": "routing and middleware setup", "ecosystem": "npm"},
    {"name": "Slim", "topic": "routing and middleware setup"},
    {"name": "Slim Framework", "topic": "routing and middleware setup"},
    {"name": "slim/slim", "topic": "routing and middleware setup"},
    {"name": "slim", "topic": "routing and middleware setup", "ecosystem": "composer"},
    {"name": "Slim", "topic": "routing and middleware setup", "ecosystem": "pypi"},
])
def test_the_php_run_s_framework_is_read_from_its_own_documentation_however_it_is_asked(tmp_path, monkeypatch, call):
    """Each call as the architects made them."""
    asked: list[str] = []
    monkeypatch.setattr(docs, "_fetch", _the_registries(asked))

    answer = docs.build_docs_tool(_a_run_in(tmp_path, "PHP")).invoke(call)

    assert "addErrorMiddleware" in answer["excerpt"], answer
    assert "template engine" not in answer["excerpt"]
    assert not [url for url in asked if "npmjs" in url or "jsdelivr" in url or "pypi.org" in url], asked


def test_a_library_of_that_name_in_another_language_s_project_is_still_read_as_asked(tmp_path, monkeypatch):
    """`Slim` is a framework of PHP only: a JavaScript project asking for it means the npm package."""
    asked: list[str] = []
    monkeypatch.setattr(docs, "_fetch", _the_registries(asked))

    answer = docs.build_docs_tool(_a_run_in(tmp_path, "JavaScript")).invoke({"name": "slim", "topic": "routing"})

    assert "template engine" in answer["excerpt"]


@pytest.mark.parametrize("ecosystem, name, package", [
    ("packagist", "Slim", "slim/slim"),
    ("packagist", "Slim Framework", "slim/slim"),
    ("packagist", "slim 4", "slim/slim"),
    ("packagist", "Laravel", "laravel/framework"),
    ("maven", "Spring Boot", "org.springframework.boot:spring-boot-starter-parent"),
    ("maven", "spring-boot", "org.springframework.boot:spring-boot-starter-parent"),
    ("rubygems", "Ruby on Rails", "rails"),
    ("go", "Gin", "github.com/gin-gonic/gin"),
    ("npm", "Next.js", "next"),
])
def test_a_framework_s_common_name_is_its_registry_s_package(ecosystem, name, package):
    from app.stacks.framework_names import registry_name

    assert registry_name(ecosystem, name) == package


@pytest.mark.parametrize("ecosystem, name", [
    ("rubygems", "rack"),       # a library the Sinatra pack works with, not Sinatra
    ("crates", "tokio"),        # beside axum, not axum
    ("npm", "@hono/node-server"),
    ("npm", "node"),
    ("pypi", "uvicorn"),
    ("npm", "slim"),            # PHP's framework, not npm's
])
def test_a_library_beside_a_framework_or_of_another_language_is_not_taken_for_it(ecosystem, name):
    from app.stacks.framework_names import registry_name

    assert registry_name(ecosystem, name) == ""


def _bytes_from(pages: dict[str, object]):
    def fetch(url, *args, **kwargs):
        if url not in pages:
            return 404, b"{}"
        return 200, json.dumps(pages[url]).encode()

    return fetch


def test_the_registry_answers_for_the_framework_asked_by_its_common_name():
    fetch = _bytes_from({"https://repo.packagist.org/p2/slim/slim.json": {"packages": {"slim/slim": [
        {"version": "4.16.0", "require": {"php": "^7.4 || ^8.0"}}]}}})

    found = package_registry.look_up("composer", "Slim", fetch=fetch)

    assert (found["package"], found["version"], found["asked_as"]) == ("slim/slim", "4.16.0", "Slim")


def test_the_java_run_s_framework_asked_of_another_registry_is_answered_from_its_own(tmp_path, monkeypatch):
    """Java runs asked PyPI and npm for `spring-boot` and were told there was no such package."""
    root = _a_run_in(tmp_path, "Java")
    metadata = (b"<metadata><versioning><release>4.2.0</release><versions><version>4.2.0</version></versions>"
                b"</versioning></metadata>")
    monkeypatch.setattr(package_registry, "_fetch", lambda url, *a, **k: (200, metadata)
                        if url.endswith("/spring-boot-starter-parent/maven-metadata.xml") else (404, b"{}"))

    found = package_registry.build_package_lookup_tool(root).invoke({"ecosystem": "pypi", "name": "spring-boot"})

    assert (found["ecosystem"], found["package"], found["version"]) == (
        "maven", "org.springframework.boot:spring-boot-starter-parent", "4.2.0")


def test_a_name_an_install_writes_is_looked_up_exactly_as_written():
    """The dependency gate refuses a name the registry does not have; it is never answered for another package."""
    fetch = _bytes_from({"https://proxy.golang.org/github.com/gin-gonic/gin/@latest": {"Version": "v1.11.0"}})

    found = package_registry.look_up("go", "gin", fetch=fetch, common_name=False)

    assert found.get("missing") is True


@pytest.mark.parametrize("ecosystem, name, pages, readme_url", [
    ("rubygems", "sinatra",
     {"https://rubygems.org/api/v1/gems/sinatra.json": {"source_code_uri": "https://github.com/sinatra/sinatra"}},
     "https://raw.githubusercontent.com/sinatra/sinatra/HEAD/README.md"),
    ("maven", "org.springframework.boot:spring-boot-starter-parent", {
        "https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-parent/maven-metadata.xml":
            "<metadata><versioning><release>4.2.0</release></versioning></metadata>",
        "https://repo1.maven.org/maven2/org/springframework/boot/spring-boot-starter-parent/4.2.0/"
        "spring-boot-starter-parent-4.2.0.pom":
            # As Maven Central serves a POM: a schema location in a namespace of its own.
            '<project xmlns="http://maven.apache.org/POM/4.0.0" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
            'xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">'
            "<scm><url>https://github.com/spring-projects/spring-boot</url></scm></project>"},
     "https://raw.githubusercontent.com/spring-projects/spring-boot/HEAD/README.adoc"),
    ("nuget", "Microsoft.Data.Sqlite", {
        "https://api.nuget.org/v3-flatcontainer/microsoft.data.sqlite/index.json": {"versions": ["8.0.0", "9.0.0-rc1"]},
        "https://api.nuget.org/v3-flatcontainer/microsoft.data.sqlite/8.0.0/microsoft.data.sqlite.nuspec":
            '<package xmlns="http://schemas.microsoft.com/packaging/2013/05/nuspec.xsd"><metadata>'
            '<repository type="git" url="https://github.com/dotnet/efcore" /></metadata></package>'},
     "https://raw.githubusercontent.com/dotnet/efcore/HEAD/README.md"),
])
def test_a_registry_with_no_readme_of_its_own_is_read_from_the_source_it_names(ecosystem, name, pages, readme_url):
    def fetch(url):
        if url == readme_url:
            return 200, "# The library\n\n## Usage\nOpen a connection and run a query.\n", "text/plain"
        page = pages.get(url)
        if page is None:
            return 404, "", "text/html"
        return 200, page if isinstance(page, str) else json.dumps(page), "application/json"

    answer = docs.read(name, "connection query usage", ecosystem, fetch=fetch)

    assert "Open a connection" in answer["excerpt"] and answer["source"] == [readme_url]


def test_what_the_model_is_told_of_read_docs_avoids_the_banned_words():
    tool = docs.build_docs_tool()
    refused = docs.read("junit", "assertions", "maven", fetch=lambda url: (404, "", ""))

    assert "packagist" in tool.description and "Slim" in tool.description
    assert not BANNED.search(tool.description) and not BANNED.search(refused["error"])
