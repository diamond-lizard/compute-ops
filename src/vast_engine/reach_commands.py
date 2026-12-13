"""Render SSH and SCP commands for callers without executing them."""

import shlex
from pathlib import Path

from vast_engine.openssh_options import (
    SCP_COMMAND,
    SSH_COMMAND,
    connection_options,
)
from vast_engine.ssh_target import SshTarget


def reach_command(target: SshTarget, known_hosts: Path) -> str:
    """Return the ssh command that reaches one instance, ready to paste."""
    return shlex.join(
        [
            SSH_COMMAND,
            *connection_options(target, known_hosts),
            "-p",
            str(target.port),
            target.destination,
        ]
    )


def fetch_command(
    target: SshTarget,
    known_hosts: Path,
    remote_path: str,
) -> str:
    """Return the scp command that copies one remote path back here."""
    return shlex.join(
        [
            SCP_COMMAND,
            *connection_options(target, known_hosts),
            "-P",
            str(target.port),
            f"{target.destination}:{remote_path}",
            ".",
        ]
    )
