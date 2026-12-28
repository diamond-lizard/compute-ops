#!/usr/bin/env python3
# Imported by the blacklist command tests, which run with make pytest.
"""Run the real commands against one disposable state directory."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from cli_local_maintenance_support import unasked, write_config
from cli_resource_action_world import no_transport
from click.testing import CliRunner

from compute_ops.cli.action_session import ActionHost
from compute_ops.cli.blacklist import blacklist_command
from compute_ops.cli.blacklist_host import Host
from compute_ops.cli.marketplace import Host as MarketHost
from compute_ops.core.confirmation import Confirmation
from compute_ops.providers.vast.setup_provider_probe import SetupServices

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Never

    from click.testing import Result

NOW: Final = 1_700_000_000_000_000
NOW_SHOWN: Final = "2023-11-14T22:13:20+00:00"


def _unused(*_: object) -> Never:
    message = "No credential, session or account check expected"
    raise AssertionError(message)


def unused_actions() -> ActionHost:
    """Fail a command which reads a key, opens a session or asks."""
    services = SetupServices(_unused, no_transport, _unused)
    confirmation = Confirmation(ask=unasked)
    return ActionHost(MarketHost({}, services), _unused, confirmation, lambda: NOW)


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
        command = blacklist_command(lambda: Host({}, lambda: NOW, unused_actions()))
        line = [action, "--config-file", str(path), *args]
        return CliRunner().invoke(command, line)

    def add(self, numbers: str, *args: str) -> Result:
        """Add Vast machines, named as a number, a list, ranges or both."""
        return self.run("add", "--provider", "vast", *args, numbers)

    def remove(self, numbers: str) -> Result:
        """Remove Vast machines, named as a number, a list, ranges or both."""
        return self.run("remove", "--provider", "vast", numbers)


def outcome(done: Result) -> tuple[int, str, str]:
    """Return the exit code, stdout and stderr of one invocation."""
    return done.exit_code, done.stdout, done.stderr
