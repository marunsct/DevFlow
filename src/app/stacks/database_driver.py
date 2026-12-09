"""A database the brief names, chosen for the stack, with no driver in any dependency file (LF.2134).

Measured on a medium run: the brief named PostgreSQL, the stack chose it, and the service's `requirements.txt` held no
driver for it - the product could reach the database only through a fallback nothing tested. Nothing had checked that
the dependency files hold what talks to the database the brief asked for.

At release, with no model: when the brief and the stack decision both name one of the engines of `DRIVERS`, and none
of the project's dependency files declares a driver of that engine (read by `app.analysis.manifests.declares`), the
release says so as a note (`NO_DRIVER`). Conservative: a project with a dependency file the shared reader cannot read
(a Gradle build, a `setup.py`) is not judged, an ORM that carries its own engine counts as a driver, and an engine the
table does not list is never named. A product that does not start because of it is held by the release's own start
check, not here.
"""
from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

#: How the release note opens; `app.completion_verdict` reads it as a note.
NO_DRIVER = "A database the brief names has no driver in the project's dependency files:"

#: Each engine: (its name for the reader, how a brief or a stack names it, the packages that talk to it in each
#: ecosystem, as `app.analysis.manifests.ecosystem_of` names them). An ORM or a client that carries its own engine is
#: listed too, so its project is never told it lacks a driver.
DRIVERS: tuple[tuple[str, re.Pattern[str], dict[str, tuple[str, ...]]], ...] = (
    ("PostgreSQL", re.compile(r"\bpostgres(?:ql)?\b", re.I), {
        "python": ("psycopg", "psycopg2", "psycopg2-binary", "psycopg-binary", "asyncpg", "pg8000"),
        "node": ("pg", "postgres", "pg-promise", "@prisma/client", "prisma", "@neondatabase/serverless",
                 "@vercel/postgres"),
        "go": ("github.com/jackc/pgx/v5", "github.com/jackc/pgx/v4", "github.com/lib/pq", "gorm.io/driver/postgres"),
        "rust": ("tokio-postgres", "postgres", "sqlx", "diesel", "sea-orm"),
        "jvm": ("postgresql", "r2dbc-postgresql"),
        "ruby": ("pg",),
        "dotnet": ("Npgsql", "Npgsql.EntityFrameworkCore.PostgreSQL"),
    }),
    ("MySQL", re.compile(r"\bmysql\b|\bmariadb\b", re.I), {
        "python": ("mysqlclient", "pymysql", "mysql-connector-python", "aiomysql", "asyncmy"),
        "node": ("mysql", "mysql2", "@prisma/client", "prisma", "mariadb"),
        "go": ("github.com/go-sql-driver/mysql", "gorm.io/driver/mysql"),
        "rust": ("mysql", "mysql_async", "sqlx", "diesel", "sea-orm"),
        "jvm": ("mysql-connector-java", "mysql-connector-j", "mariadb-java-client"),
        "ruby": ("mysql2", "trilogy"),
        "dotnet": ("MySql.Data", "MySqlConnector", "Pomelo.EntityFrameworkCore.MySql"),
    }),
    ("MongoDB", re.compile(r"\bmongo(?:db)?\b", re.I), {
        "python": ("pymongo", "motor", "mongoengine", "beanie"),
        "node": ("mongodb", "mongoose", "@prisma/client", "prisma"),
        "go": ("go.mongodb.org/mongo-driver", "go.mongodb.org/mongo-driver/v2"),
        "rust": ("mongodb",),
        "jvm": ("mongodb-driver-sync", "mongodb-driver-reactivestreams", "spring-boot-starter-data-mongodb"),
        "ruby": ("mongo", "mongoid"),
        "dotnet": ("MongoDB.Driver",),
    }),
)

#: Dependency files the shared reader reads (`manifests.declares`), by name; a .NET project file by its suffix.
_READ = frozenset({"package.json", "pyproject.toml", "requirements.txt", "requirements-dev.txt", "go.mod",
                   "Cargo.toml", "pom.xml", "Gemfile", "composer.json"})
#: Dependency files it does not read: a project holding one is not judged.
_NOT_READ = frozenset({"setup.py", "setup.cfg", "Pipfile", "build.gradle", "build.gradle.kts", "mix.exs",
                       "deno.json", "packages.config", "Directory.Packages.props"})


def _the_dependency_files(root: Path) -> tuple[dict[str, str], bool]:
    """(each dependency file the reader reads, by its path under `root`, with its text; whether the project holds one
    it does not read)."""
    from app.tools.repository import INSTALLED_DIRECTORIES

    files: dict[str, str] = {}
    unread = False
    for directory, folders, names in os.walk(root):
        folders[:] = [f for f in folders if f not in INSTALLED_DIRECTORIES and not f.startswith(".")]
        for name in names:
            if name in _NOT_READ or name.endswith(".fsproj"):
                unread = True
            elif name in _READ or name.endswith(".csproj"):
                try:
                    path = Path(directory, name)
                    files[path.relative_to(root).as_posix()] = path.read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
        if len(files) > 60:
            break
    return files, unread


def _the_stack_s_database(state: Any) -> str:
    stack = getattr(state.get("stack_selection"), "technology_stack", None) if hasattr(state, "get") else None
    return str(getattr(stack, "database", "") or "")


def without_a_driver(root: str | Path, brief: str, stack_database: str) -> list[str]:
    """The engines of `DRIVERS` the brief and the stack's database both name for which no dependency file under `root`
    declares a driver; [] when every one has one, none is named, or the project holds a file the reader cannot read.
    Never raises."""
    try:
        from app.analysis import manifests

        named = [(engine, drivers) for engine, said, drivers in DRIVERS
                 if said.search(str(brief or "")) and said.search(str(stack_database or ""))]
        if not named:
            return []
        files, unread = _the_dependency_files(Path(root))
        if unread or not files:
            return []
        missing: list[str] = []
        for engine, drivers in named:
            judged = [(name, text, drivers.get(manifests.ecosystem_of(name), ())) for name, text in files.items()]
            if not any(packages for _, _, packages in judged):
                continue
            if any(manifests.declares(name, text, package) for name, text, packages in judged for package in packages):
                continue
            missing.append(f"{engine} ({', '.join(f'`{name}`' for name, _, packages in judged if packages)})")
        return missing
    except Exception:  # noqa: BLE001 - nothing named, as before
        logger.debug("Could not read the project's dependency files for a database driver", exc_info=True)
        return []


def release_gaps(state: Any, root: str | Path) -> list[str]:
    """The release's note for each database the brief names with no driver in the project's dependency files; [] for
    none. Never raises."""
    try:
        brief = str(getattr(state.get("document"), "text", "") or "")
        missing = without_a_driver(root, brief, _the_stack_s_database(state))
    except Exception:  # noqa: BLE001 - nothing named
        return []
    return [f"{NO_DRIVER} {each}. The product cannot talk to the database the brief asks for without one; add its "
            "driver to the dependency file the product installs from." for each in missing]


__all__ = ["DRIVERS", "NO_DRIVER", "release_gaps", "without_a_driver"]
