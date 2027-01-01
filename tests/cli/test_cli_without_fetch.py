#!/usr/bin/env python3
# Check the command line offers no fetch command.
"""Asked through the real root group, which imports nothing for unknown names."""

from click.testing import CliRunner

from compute_ops.main import cli


def test_there_is_no_fetch_command() -> None:
    result = CliRunner().invoke(cli, ["fetch"])
    assert result.exit_code == 2
    assert "No such command 'fetch'" in result.output
