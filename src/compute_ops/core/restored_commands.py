#!/usr/bin/env python3
# Render strict ssh and scp commands around a restored pin's saved address.
"""The saved address and managed key file of a restored pin, as pasteable commands.

Every option that could let a configuration file reinterpret the endpoint or
widen trust is pinned off. The command connects to the saved address and uses
only the managed slot file for host-key trust.

A copied command does not freeze the key. It reads the slot file when run, so
it may use a replacement key after rotation or installation replacement.
"""

import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.checked_command import checked_options
from compute_ops.core.openssh_options import SCP_COMMAND, SSH_COMMAND

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget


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
