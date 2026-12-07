"""A long-running server must be recognised in every ecosystem, not just one.

`_SERVER_COMMANDS` held seven names, all JavaScript, plus two Python modules.
Every other way of starting a server - `rails server`, `flask run`,
`uvicorn`, `dotnet run`, `php -S`, `mix phx.server`, `ng serve` - ran until
the timeout and returned nothing, and the agent then retried it. That is the
pattern that cost one run.

The timeout scaling added the same day made it cost more: on a Rust or Java
stack an undetected server now waits several times as long before the harness
says anything. A fix in one place made an old gap more expensive, which is
worth recording on its own.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import _starts_a_server

SERVERS = [
    ["rails", "server"],
    ["bundle", "exec", "rails", "s"],
    ["flask", "run"],
    ["python3", "-m", "uvicorn", "main:app"],
    ["python3", "-m", "http.server"],
    ["gunicorn", "app:app"],
    ["dotnet", "run"],
    ["dotnet", "watch"],
    ["php", "-S", "localhost:8000"],
    ["mix", "phx.server"],
    ["ng", "serve"],
    ["npm", "start"],
    ["npm", "run", "dev"],
    ["npx", "serve"],
    ["vite"],
    ["nodemon", "server.js"],
    ["python3", "manage.py", "runserver"],
    ["deno", "task", "dev"],
    # Running the package an install put there is still the real thing.
    ["serve", "-s", "dist"],
    ["npx", "vite"],
]

NOT_SERVERS = [
    ["npm", "test"],
    ["npm", "install"],
    ["npm", "run", "build"],
    ["go", "build"],
    ["go", "test", "./..."],
    ["vite", "build"],
    ["node", "--test"],
    ["pytest", "-q"],
    ["cargo", "build"],
    ["cargo", "test"],
    ["dotnet", "build"],
    ["python3", "app.py"],
    ["git", "status"],
    ["ls", "-la"],
    ["webpack-dev-server", "--help"],
    # `dev`, `start` and `watch` only count behind a runner that has them.
    ["start"],
    ["./dev"],
    # A module name counts only behind `-m`; a file merely called like one is not a server.
    ["python3", "somewhere/gunicorn_config.py"],
]


@pytest.mark.parametrize("command", SERVERS, ids=lambda c: " ".join(c)[:28])
def test_a_server_is_recognised(command):
    assert _starts_a_server(command), (
        f"`{' '.join(command)}` runs until the timeout and returns nothing"
    )


@pytest.mark.parametrize("command", NOT_SERVERS, ids=lambda c: " ".join(c)[:28])
def test_a_command_that_terminates_is_not_called_a_server(command):
    assert _starts_a_server(command) is None, (
        f"`{' '.join(command)}` finishes on its own and must be allowed to run"
    )


# ---------------------------------------------------------------------------
# Installing a server is not running one.
#
# Measured live on one run: `specialist_backend_2` was refused
# `npm install -D serve` twice, told "it runs until it is stopped, and nothing
# here will stop it" about a command that would have exited in seconds. Every
# word-matching check here saw `serve` and called it a server.
#
# `serve` has been in `_SERVER_COMMANDS` since long before that list was
# widened, so the false positive is older than the widening - it simply had
# no install grammar to check against until one existed.
# ---------------------------------------------------------------------------

INSTALLS_NOT_SERVERS = [
    ["npm", "install", "-D", "serve"],
    ["npm", "install", "serve"],
    ["npm", "i", "-D", "vite"],
    ["yarn", "add", "next"],
    ["pnpm", "add", "-D", "nodemon"],
    ["pip", "install", "uvicorn"],
    ["pip", "install", "gunicorn"],
    ["cargo", "add", "axum"],
    ["gem", "install", "puma"],
    ["composer", "require", "symfony/http-kernel"],
]


@pytest.mark.parametrize("command", INSTALLS_NOT_SERVERS, ids=lambda c: " ".join(c)[:26])
def test_installing_a_server_package_is_not_starting_one(command):
    assert _starts_a_server(command) is None, (
        f"`{' '.join(command)}` adds a package and exits; refusing it as a "
        "long-running server blocks a legitimate install"
    )
