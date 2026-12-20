"""Render SSH and SCP commands for callers without executing them.

A command is only ever rendered around a known-hosts path the state layer has
proven current. Without one there is nothing to render: no command, and no
path that a caller could mistake for a recorded key.
"""

import shlex
from typing import TYPE_CHECKING

from compute_ops.core.openssh_options import (
    SCP_COMMAND,
    SSH_COMMAND,
    HostKeyTrust,
    connection_options,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget


def reach_command(target: SshTarget, known_hosts: Path | None) -> str | None:
    """Return the ssh command that reaches one instance, ready to paste."""
    if known_hosts is None:
        return None
    options = connection_options(target, known_hosts, HostKeyTrust.PINNED)
    return shlex.join(
        [SSH_COMMAND, *options, "-p", str(target.port), target.destination]
    )


def fetch_command(
    target: SshTarget,
    known_hosts: Path | None,
    remote_path: str,
) -> str | None:
    """Return the scp command that copies one remote path back here."""
    if known_hosts is None:
        return None
    options = connection_options(target, known_hosts, HostKeyTrust.PINNED)
    return shlex.join(
        [
            SCP_COMMAND,
            *options,
            "-P",
            str(target.port),
            f"{target.destination}:{remote_path}",
            ".",
        ]
    )
