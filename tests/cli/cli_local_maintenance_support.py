#!/usr/bin/env python3
# Imported by the local state command tests, which run with make pytest.
"""Run the real commands against one disposable state directory."""

import io
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from migration_source_support import fingerprint

from compute_ops.cli.local_maintenance import (
    backup_state_command,
    migrate_state_command,
)
from compute_ops.cli.local_maintenance_host import Host
from compute_ops.core.confirmation import Confirmation
from compute_ops.maintenance import migrate_state

if TYPE_CHECKING:
    from pathlib import Path

    import click

    from compute_ops.cli.local_maintenance_host import Migrate


class Terminal(io.StringIO):
    """An input stream that reports somebody at a terminal."""

    def isatty(self) -> bool:
        """Report a terminal."""
        return True


def unasked(_: str) -> str:
    """Fail a test in which nothing should be asked."""
    message = "No confirmation expected"
    raise AssertionError(message)


def write_config(folder: Path, state_dir: str) -> Path:
    """Write a config whose provider settings are unusable on purpose."""
    path = folder / "config.yml"
    config = {"state_dir": state_dir, "providers": "CHANGE_ME"}
    path.write_text(json.dumps(config), encoding="utf-8")
    return path


@dataclass
class Operator:
    """A config folder and terminal around one disposable state directory."""

    folder: Path
    capsys: pytest.CaptureFixture[str]

    @property
    def state(self) -> Path:
        """Name the state directory the config points at."""
        return self.folder / "state"

    def run(
        self, command: click.Command, *args: str, state_dir: str | None = None
    ) -> tuple[object, str, str]:
        """Return the exit code, stdout and stderr of one invocation."""
        path = write_config(self.folder, state_dir or str(self.state))
        with pytest.raises(SystemExit) as stop:
            command.main(["--config-file", str(path), *args], prog_name="state")
        captured = self.capsys.readouterr()
        return stop.value.code, captured.out, captured.err

    def backup(
        self, *args: str, state_dir: str | None = None
    ) -> tuple[object, str, str]:
        """Run backup-state, which must never ask or migrate anything."""
        host = Host({}, fingerprint, Confirmation(ask=unasked), migrate_state)
        command = backup_state_command(lambda: host)
        return self.run(command, *args, state_dir=state_dir)

    def migrate(
        self,
        confirmation: Confirmation,
        *args: str,
        workflow: Migrate = migrate_state,
    ) -> tuple[object, str, str]:
        """Run migrate-state, with the public workflow unless one is supplied."""
        host = Host({}, fingerprint, confirmation, workflow)
        return self.run(migrate_state_command(lambda: host), *args)
