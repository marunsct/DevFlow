"""`which serve` asks where a server is. It does not start one.

`_starts_a_server` matches on the *argument* rather than the executable, because these commands arrive as `npx serve`
and `npx --yes serve`. Measured on the stored runs, `which serve` and `ls -la node_modules/serve` were both refused with
"it runs until it is stopped, and nothing here will stop it" - one run's test round was only checking whether the server
binary was installed. A program that only inspects is not a server; `tail` stays off that list, as `tail -f` does run
until it is stopped.
"""

from __future__ import annotations

import pytest

from app.tools.sandbox import _starts_a_server


@pytest.mark.parametrize("command", [
    ["which", "serve"],
    ["ls", "-la", "node_modules/serve"],
    ["grep", "serve", "package.json"],
    ["npx", "which", "serve"],
    ["npx", "--yes", "which", "serve"],
    ["/usr/bin/which", "serve"],
    ["find", ".", "-name", "serve"],
    ["type", "serve"],
    ["whereis", "serve"],
    ["stat", "node_modules/serve"],
    ["wc", "-l", "serve"],
    ["echo", "serve"],
    ["realpath", "node_modules/serve"],
    ["vite", "build"],
    ["npm", "install", "-D", "serve"],
])
def test_a_command_that_only_looks_or_terminates_is_not_a_server(command):
    assert _starts_a_server(command) is None, command


@pytest.mark.parametrize("command, named", [
    (["npx", "serve", "todo-app", "-p", "3000"], "serve"),
    (["serve", "."], "serve"),
    (["npm", "run", "dev"], "dev"),
    (["python3", "-m", "http.server"], "http.server"),
    (["tail", "-f", "serve"], "serve"),
])
def test_a_real_server_is_still_caught(command, named):
    assert _starts_a_server(command) == named


def test_a_server_behind_a_delegating_runner_is_still_caught():
    assert _starts_a_server(["npx", "vite", "dev"]) is not None
