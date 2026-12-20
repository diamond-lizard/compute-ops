#!/usr/bin/env python3
# Build strict scp argument lists whose operands cannot be misread.
"""Copy commands for one instance, always against the recorded key.

scp is required to use SFTP with ``-s``, so a version without it fails instead of
falling back to a remote shell, and a remote path is passed exactly as written.
The server expands wildcards in a requested path, so a path holding any is
refused rather than escaped. A remote path is absolute and printable. The local
end is always spelled as a local path, and ``--`` ends the options first.
"""

import os
from typing import TYPE_CHECKING

from compute_ops.core.openssh_options import (
    SCP_COMMAND,
    HostKeyTrust,
    connection_options,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.command_runner import CommandResult
    from compute_ops.providers.base.ssh_target import SshTarget

_WILDCARDS = frozenset("*?[]{}\\")


class UnsafeCopyPathError(ValueError):
    """Raised for a path or account that could be read as anything but itself."""


class CopyFailedError(Exception):
    """Raised when scp ran and reported failure; its raw output is never kept."""

    def __init__(self, status: int) -> None:
        """Keep the exit status, which is all that is reported."""
        self.status = status
        super().__init__(f"scp exited with {status}")


def copied(result: CommandResult) -> CommandResult:
    """Return ``result`` if scp succeeded, and refuse it otherwise."""
    if result.status:
        raise CopyFailedError(result.status)
    return result


def _remote(target: SshTarget, path: str) -> str:
    """Return ``user@host:path`` once the path is one literal absolute path."""
    if not path.startswith("/") or not path.isprintable() or _WILDCARDS & set(path):
        message = f"Refusing a remote path that is not one literal path: {path!r}"
        raise UnsafeCopyPathError(message)
    return f"{target.destination}:{path}"


def _local(path: str | os.PathLike[str]) -> str:
    """Spell a local path so scp cannot take it for a host or an option."""
    text = os.fspath(path)
    if not text or not text.isprintable():
        message = f"Refusing an unusable local path: {text!r}"
        raise UnsafeCopyPathError(message)
    if text.startswith(("/", "./", "../")) or text in {".", ".."}:
        return text
    return f"./{text}"


def _scp(target: SshTarget, known_hosts: Path, *operands: str) -> list[str]:
    """Return the whole command, which only ever insists on the recorded key."""
    options = connection_options(target, known_hosts, HostKeyTrust.PINNED)
    return [SCP_COMMAND, *options, "-s", "--", *operands]


def download_command(
    target: SshTarget,
    known_hosts: Path,
    remote_path: str,
    destination: str | os.PathLike[str] = ".",
) -> list[str]:
    """Return the command that copies one remote path to a local one."""
    remote = _remote(target, remote_path)
    return _scp(target, known_hosts, remote, _local(destination))


def upload_command(
    target: SshTarget, known_hosts: Path, source: Path, remote_path: str
) -> list[str]:
    """Return the command that copies one local file onto an instance."""
    remote = _remote(target, remote_path)
    return _scp(target, known_hosts, _local(source), remote)
