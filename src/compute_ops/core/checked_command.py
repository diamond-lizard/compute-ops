#!/usr/bin/env python3
# Build strict SSH arguments without relying on ambient configuration.
"""The ssh command for a connection whose pin was proven at the moment of use.

It is the ordinary pinned command and nothing else: the shared options already
read no ssh_config and pin off every setting that could redirect, alias,
canonicalise or share a connection.
"""

from typing import TYPE_CHECKING

from compute_ops.core.openssh_options import HostKeyTrust, ssh_command

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget


def checked_command(target: SshTarget, known_hosts: Path, remote: str) -> list[str]:
    """Return the whole strict command, as a list, for a runner to execute."""
    return ssh_command(target, known_hosts, HostKeyTrust.PINNED, remote)
