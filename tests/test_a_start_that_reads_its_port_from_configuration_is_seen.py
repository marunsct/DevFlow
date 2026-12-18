"""The handoff score sees a port read through a configuration lookup by name.

Measured: a .NET service read its port as `configuration["PORT"]`, passed every hidden test started on a chosen
port, and was scored as a start that does not read it.
"""
from pathlib import Path

import pytest

from scripts.bench.score import handoff


@pytest.mark.parametrize("line", ['var port = configuration["PORT"];', 'var port = builder.Configuration["PORT"];',
                                  'var port = config.GetValue<int>("PORT");'])
def test_a_port_read_from_the_configuration_counts(tmp_path: Path, line):
    (tmp_path / "start.sh").write_text("#!/bin/sh\nexec dotnet run\n")
    (tmp_path / "Program.cs").write_text(line + "\n")

    assert handoff(tmp_path)["handoff"]["start_reads_its_port"] is True
