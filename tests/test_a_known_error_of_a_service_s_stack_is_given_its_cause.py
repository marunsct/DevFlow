"""A defect carrying an error its stack's pack knows reaches the fixer with that error's cause, once.

Each row is a measured failure where fixers rewrote the wrong files round after round because nothing named the cause:
- Spring: a `@Configuration` class took a bean it declared itself (a bean cycle) - two sprint attempts;
  `SQLITE_CANTOPEN` and `path to '...' does not exist` because the driver creates the file and never its folder, and
  the folder was created in a `CommandLineRunner`, after the repositories connected - three test rounds, two runs;
  "Unable to determine Dialect without JDBC metadata" - three rounds on `pom.xml`.
- Slim: "Could not detect any PSR-17 ResponseFactory" (39 repeats, the autoloader set-up); Slim 3's callable handler
  in a Slim 4 middleware; `AppFactory::create($container)`; an uncaught `HttpNotFoundException` (64 and 81 times);
  Slim's HTML error page for a blank title, two attempts.
- Go: `undefined: json` 174 times in files that used a standard package they did not import.
- Sinatra: a store in a helper's `@store ||=` lost nine of ten concurrent creates (a new app object per request).
- Python: a sqlite3 connection used on another thread, which a lock does not fix; tests and code disagreeing on a
  signature (three held-out runs re-planned until they failed); a generator used as a context manager.
"""
from __future__ import annotations

import re

import pytest

from app.acceptance.concurrent_write_probe import CONCURRENT_WRITES_LOST
from app.agents.specialists import ReportedDefect
from app.plugins.seed import SEED_INSTRUCTIONS
from app.stacks import contract, pack_named
from app.stacks.known_errors import KNOWN_CAUSE, with_known_causes

BANNED = re.compile(r"\b(?:task|tasks|to-do|todo|button|click|checkbox)\b", re.I)
PYTHON_PACKS = ("python-http-api", "python-flask-api", "python-library", "python-cli")


def _given(tmp_path, pack: str, said: str) -> str:
    contract.write(tmp_path, pack_named(pack), "notes-api", "Notes")
    (defect,) = with_known_causes(tmp_path, [ReportedDefect(
        description="The product does not start for the acceptance suite.", severity="major",
        reproduction_steps="sh start.sh", expected_behavior="it answers", actual_behavior=said, affected_files=[],
        owner="backend")])
    return defect.actual_behavior


@pytest.mark.parametrize("pack, said, facts", [
    ("java-spring-api", "APPLICATION FAILED TO START\nDescription:\n\nThe dependencies of some of the beans in the "
     "application context form a cycle:\n\n|  databaseConfig defined in URL [jar:nested:/workspace/app.jar]",
     ["`@Bean` method"]),
    ("java-spring-api", "Caused by: org.sqlite.SQLiteException: [SQLITE_CANTOPEN] Unable to open the database file "
     "(unable to open database file)", ["DATA_DIR", "CommandLineRunner", "before those run"]),
    ("java-spring-api", "java.sql.SQLException: path to 'test-results/acceptance-data-39067/notes.db': "
     "'/workspace/notes-api/test-results/acceptance-data-39067' does not exist",
     ["createDirectories", "CommandLineRunner", "before those run"]),
    ("java-spring-api", "[WebServer] Caused by: org.hibernate.HibernateException: Unable to determine Dialect without "
     "JDBC metadata (please set 'jakarta.persistence.jdbc.url' for common cases or 'hibernate.dialect' when a custom "
     "Dialect implementation must be provided)", ["SQLiteDialect", "DATA_DIR"]),
    ("php-slim-api", "PHP Fatal error:  Uncaught RuntimeException: Could not detect any PSR-17 ResponseFactory "
     "implementations. Please install a supported implementation in order to use `AppFactory::create()`.",
     ["dump-autoload"]),
    ("php-slim-api", "[WebServer] PHP Fatal error:  Uncaught TypeError: {closure:bootstrap_app():35}(): Argument #2 "
     "($handler) must be of type callable, Psr\\Http\\Server\\RequestHandlerInterface@anonymous given, called in "
     "/workspace/notes-api/vendor/slim/slim/Slim/MiddlewareDispatcher.php", ["$handler->handle($request)"]),
    ("php-slim-api", "[WebServer] PHP Fatal error:  Uncaught TypeError: Slim\\Factory\\AppFactory::create(): Argument "
     "#1 ($responseFactory) must be of type ?Psr\\Http\\Message\\ResponseFactoryInterface, "
     "Psr\\Container\\ContainerInterface@anonymous given, called in /workspace/notes-api/src/Service.php on line 97",
     ["AppFactory::setContainer($container)"]),
    ("php-slim-api", "[WebServer] PHP Fatal error:  Uncaught Slim\\Exception\\HttpNotFoundException: Not found. in "
     "/workspace/notes-api/vendor/slim/slim/Slim/Middleware/RoutingMiddleware.php:76",
     ["addErrorMiddleware", "is registered"]),
    ("php-slim-api", "Requests at the edges of the interface contract are not handled: `POST /notes` with `title` "
     "only spaces answered 500 (it said: an HTML page, \"Slim Application Error\")",
     ["not blank after `trim()`", "`InvalidArgumentException`"]),
    ("go-http-api", "notes-api/server.go line 41: undefined: json", ["import block", "encoding/json"]),
    ("ruby-sinatra-api", f"{CONCURRENT_WRITES_LOST} `POST /notes` was sent 10 creates at once; 1 was kept.",
     ["a new app object for each request", "the helper every route calls return that one store"]),
    ("python-http-api", "the server printed: sqlite3.ProgrammingError: SQLite objects created in a thread can only be "
     "used in that same thread. The object was created in thread id 140584702772928 and this is thread id "
     "140584605968064.", ["check_same_thread=False", "A lock does not help"]),
    ("python-flask-api", "TypeError: create_account() takes 2 positional arguments but 3 were given",
     ["product's own code calls the function"]),
    ("python-http-api", "TypeError: f() missing 1 required positional argument: 'conn'", []),
    ("python-http-api", "TypeError: f() got an unexpected keyword argument 'conn'", []),
    ("python-http-api", "TypeError: 'generator' object does not support the context manager protocol",
     ["contextlib.contextmanager"]),
], ids=["spring-bean-cycle", "spring-cantopen", "spring-missing-folder", "spring-dialect", "slim-psr17",
        "slim-3-handler", "slim-container-first", "slim-not-found", "slim-error-page", "go-undefined",
        "sinatra-lost-writes", "python-sqlite-thread", "python-argument-count", "python-missing-argument",
        "python-unexpected-keyword", "python-generator-context"])
def test_a_known_error_is_given_its_cause(tmp_path, pack, said, facts):
    behaviour = _given(tmp_path, pack, said)

    assert KNOWN_CAUSE in behaviour
    for fact in facts:
        assert fact in behaviour
    assert not BANNED.search(behaviour)


@pytest.mark.parametrize("pack", PYTHON_PACKS)
@pytest.mark.parametrize("said", ["TypeError: f() takes 2 positional arguments but 3 were given",
                                  "TypeError: 'generator' object does not support the context manager protocol"])
def test_every_python_pack_knows_the_signature_and_context_manager_errors(tmp_path, pack, said):
    assert KNOWN_CAUSE in _given(tmp_path, pack, said)


def test_a_cause_is_given_once_and_not_to_an_error_it_does_not_explain(tmp_path):
    contract.write(tmp_path, pack_named("python-flask-api"), "items", "Items")
    defect = ReportedDefect(description="The unit tests fail.", severity="major", reproduction_steps="pytest",
                            expected_behavior="they pass", owner="backend", affected_files=[],
                            actual_behavior="TypeError: create_account() takes 2 positional arguments but 3 were given")

    twice = with_known_causes(tmp_path, with_known_causes(tmp_path, [defect]))
    other = with_known_causes(tmp_path, [defect.model_copy(update={"actual_behavior": "AssertionError: assert 500 == 401"})])

    assert twice[0].actual_behavior.count(KNOWN_CAUSE) == 1
    assert KNOWN_CAUSE not in other[0].actual_behavior


def test_fastapi_products_are_told_a_yield_dependency_s_connection_crosses_threads():
    text = SEED_INSTRUCTIONS["fastapi"]

    assert "check_same_thread=False" in text and "worker threads that need not be the same" in text
    assert not BANNED.search(text)
