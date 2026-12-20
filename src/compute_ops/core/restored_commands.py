#!/usr/bin/env python3
# Render strict ssh and scp commands around a restored pin's saved address.
"""The saved address and managed key file of a restored pin, as pasteable commands.

The commands are the ones a runner would execute: the shared strict options bar
every reinterpretation, the command connects to the saved address and uses only
the managed slot file for host-key trust.

A copied command does not freeze the key. It reads the slot file when run, so
it may use a replacement key after rotation or installation replacement.
"""

import shlex
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.checked_copy import download_command
from compute_ops.core.openssh_options import HostKeyTrust, ssh_command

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
    ssh = ssh_command(pin.target, pin.known_hosts, HostKeyTrust.PINNED)
    commands: dict[str, str | None] = {"reach": shlex.join(ssh)}
    if remote_path:
        scp = download_command(pin.target, pin.known_hosts, remote_path)
        commands["fetch"] = shlex.join(scp)
    return commands
