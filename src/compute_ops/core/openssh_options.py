"""The options every ssh and scp invocation carries, and why each is there.

``IdentitiesOnly`` offers only the configured key and ``BatchMode`` never asks.
Host-key trust is the caller's mode: only a new rental may accept a new key.
"""

from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget

SSH_COMMAND = "ssh"
SCP_COMMAND = "scp"
CONNECT_TIMEOUT_SECONDS = 10
# Other sources of trust, switched off so only the pinned file decides.
OTHER_KEY_SOURCES = (
    "GlobalKnownHostsFile=none",
    "KnownHostsCommand=none",
    "UpdateHostKeys=no",
)


class HostKeyTrust(StrEnum):
    """How a connection treats the key the host presents."""

    BOOTSTRAP = "accept-new"
    PINNED = "yes"


def connection_options(
    target: SshTarget, known_hosts: Path, trust: HostKeyTrust
) -> list[str]:
    """Return the options shared by every connection to one instance."""
    return [
        "-i",
        str(target.private_key_path),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "PasswordAuthentication=no",
        "-o",
        "BatchMode=yes",
        "-o",
        f"UserKnownHostsFile={known_hosts}",
        "-o",
        f"StrictHostKeyChecking={trust.value}",
        *(arg for value in OTHER_KEY_SOURCES for arg in ("-o", value)),
        "-o",
        f"ConnectTimeout={CONNECT_TIMEOUT_SECONDS}",
        # ssh pings the peer every 10 s and declares it dead after 30 s of
        # silence, so a dead stream fails loudly; everything covered here
        # is safe to re-run.
        "-o",
        "ServerAliveInterval=10",
        "-o",
        "ServerAliveCountMax=3",
    ]


def ssh_command(
    target: SshTarget, known_hosts: Path, trust: HostKeyTrust, remote: str
) -> list[str]:
    """Return the whole command that runs something on an instance."""
    return [
        SSH_COMMAND,
        *connection_options(target, known_hosts, trust),
        "-p",
        str(target.port),
        target.destination,
        remote,
    ]


def scp_command(
    target: SshTarget,
    known_hosts: Path,
    trust: HostKeyTrust,
    source: Path,
    destination: str,
) -> list[str]:
    """Return the whole command that copies one file onto an instance.

    scp spells the port with a capital P where ssh uses a small one, which is
    exactly the sort of detail worth keeping in one place.
    """
    return [
        SCP_COMMAND,
        *connection_options(target, known_hosts, trust),
        "-P",
        str(target.port),
        str(source),
        f"{target.destination}:{destination}",
    ]
