#!/usr/bin/env python3
# Imported by the blacklist command tests, which run with make pytest.
"""Run the real commands against one disposable state directory."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from cli_local_maintenance_support import write_config
from click.testing import CliRunner

from compute_ops.cli.blacklist import blacklist_command
from compute_ops.cli.blacklist_host import Host

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import Result

NOW: Final = 1_700_000_000_000_000
NOW_SHOWN: Final = "2023-11-14T22:13:20+00:00"


@dataclass(frozen=True, slots=True)
class Operator:
    """A config folder beside the state directory the config points at."""

    folder: Path

    @property
    def state(self) -> Path:
        """Name the state directory, which only some tests create."""
        return self.folder / "state"

    def run(self, action: str, *args: str) -> Result:
        """Invoke one blacklist command with a fixed clock."""
        path = write_config(self.folder, str(self.state))
        command = blacklist_command(lambda: Host({}, lambda: NOW))
        line = [action, "--config-file", str(path), *args]
        return CliRunner().invoke(command, line)

    def add(self, number: str, *args: str) -> Result:
        """Add one Vast machine."""
        return self.run("add", "--provider", "vast", *args, number)

    def remove(self, number: str) -> Result:
        """Remove one Vast machine."""
        return self.run("remove", "--provider", "vast", number)


def outcome(done: Result) -> tuple[int, str, str]:
    """Return the exit code, stdout and stderr of one invocation."""
    return done.exit_code, done.stdout, done.stderr
