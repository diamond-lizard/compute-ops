#!/usr/bin/env python3
# Imported by the automatic blacklist tests: an instance which refuses the key.
"""A login is refused a set number of times, then answered as ``up`` says."""

from pathlib import Path
from typing import TYPE_CHECKING

from fake_openssh import FakeOpenSsh, keys_in, option

from compute_ops.core.command_runner import CommandResult

if TYPE_CHECKING:
    from collections.abc import Sequence


class Refusing(FakeOpenSsh):
    """An instance which refuses the key for its first ``refusals`` logins."""

    def __init__(self, refusals: int) -> None:
        """Refuse that many logins."""
        super().__init__()
        self.refusals, self.logins = refusals, 0

    def ssh(self, command: Sequence[str]) -> CommandResult:
        """Count the login; a refused one still records a new host key."""
        self.logins += 1
        if self.logins > self.refusals:
            return super().ssh(command)
        said = "root@proxy: Permission denied (publickey).\r\n"
        known = Path(option(command, "UserKnownHostsFile"))
        if not keys_in(known):
            self.remember(known)
            said = f"Warning: Permanently added 'proxy' to known hosts.\r\n{said}"
        return CommandResult(255, "", said)
