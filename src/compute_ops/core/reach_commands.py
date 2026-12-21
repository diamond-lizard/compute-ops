"""Render SSH and SCP commands for callers without executing them.

A command is only ever rendered around a known-hosts path the state layer has
proven current. Without one there is nothing to render: no command, and no
path that a caller could mistake for a recorded key. The argument lists are the
very ones a runner executes, quoted once for a local shell and never for the
instance.
"""

import shlex
from typing import TYPE_CHECKING

from compute_ops.core.checked_copy import download_command
from compute_ops.core.openssh_options import HostKeyTrust, ssh_command

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget


def reach_command(target: SshTarget, known_hosts: Path | None) -> str | None:
    """Return the ssh command that reaches one instance, ready to paste."""
    if known_hosts is None:
        return None
    return shlex.join(ssh_command(target, known_hosts, HostKeyTrust.PINNED))


def fetch_command(
    target: SshTarget,
    known_hosts: Path | None,
    remote_path: str,
) -> str | None:
    """Return the scp command that copies one remote path back here."""
    if known_hosts is None:
        return None
    return shlex.join(download_command(target, known_hosts, remote_path))


def commands_for_target(
    target: SshTarget,
    known_hosts: Path | None,
    remote_path: str | None = None,
) -> dict[str, str | None]:
    """Include copy-back only when the caller supplies a remote path.

    ``known_hosts`` is the path of a pin already proven current, or None.
    Nothing is looked up or fetched, and no file is read or changed.
    """
    commands: dict[str, str | None] = {"reach": reach_command(target, known_hosts)}
    if remote_path:
        commands["fetch"] = fetch_command(target, known_hosts, remote_path)
    return commands
