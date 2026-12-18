#!/usr/bin/env python3
# Render strict ssh and scp commands around a restored pin's saved address.
"""The saved address and managed key file of a restored pin, as pasteable commands.

Every option that could let a configuration file reinterpret the endpoint or
widen trust is pinned off, so a restored command accepts only the exact saved
key from the managed slot file and connects only to the saved address.

Limit: an already emitted command names the managed slot file. It holds no lock
and does not freeze the bytes that were judged, so a later key rotation or an
installation replacement changes what that command trusts.
"""

import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.checked_command import checked_options
from vast_engine.openssh_options import SCP_COMMAND, SSH_COMMAND

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.ssh_target import SshTarget


@dataclass(frozen=True, slots=True)
class RestoredPin:
    """The saved address and the managed key file a restored pin stands for."""

    target: SshTarget
    known_hosts: Path


def restored_commands(
    pin: RestoredPin, remote_path: str | None = None
) -> dict[str, str | None]:
    """Render strict ssh, and scp copy-back when a remote path is given."""
    target = pin.target
    options = checked_options(target, pin.known_hosts)
    ssh = [SSH_COMMAND, *options, "-p", str(target.port), target.destination]
    commands: dict[str, str | None] = {"reach": shlex.join(ssh)}
    if remote_path:
        scp = [
            SCP_COMMAND,
            *options,
            "-P",
            str(target.port),
            f"{target.destination}:{remote_path}",
            ".",
        ]
        commands["fetch"] = shlex.join(scp)
    return commands
