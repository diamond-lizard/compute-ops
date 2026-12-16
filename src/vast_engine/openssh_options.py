"""The options every ssh and scp invocation carries, and why each is there.

Two of these are load-bearing rather than merely tidy. ``IdentitiesOnly`` makes
the configured key the only key offered, so which key an instance trusts is
never a matter of what an agent happened to be holding. ``BatchMode`` means a
connection never stops to ask a question, which matters when nobody is watching.

Trust in the host's key is a mode chosen by the caller, never a default: only
the first connection of a new rental may accept an unknown key, and every other
connection insists on the key already recorded.
"""

from enum import StrEnum
from pathlib import Path

from vast_engine.ssh_target import SshTarget

SSH_COMMAND = "ssh"
SCP_COMMAND = "scp"
CONNECT_TIMEOUT_SECONDS = 10


class HostKeyTrust(StrEnum):
    """How a connection treats the key the host presents."""

    BOOTSTRAP = "accept-new"
    PINNED = "yes"


def connection_options(
    target: SshTarget,
    known_hosts: Path,
    trust: HostKeyTrust,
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
        "-o",
        f"ConnectTimeout={CONNECT_TIMEOUT_SECONDS}",
        # ssh pings the peer every 10 s, keeping NAT and proxy state warm,
        # and declares it dead after 30 s of silence instead of never: a
        # dead stream then fails loudly, and every operation covered here
        # is safe to re-run. 10/3 mirrors the cadence of vast.ai's own
        # tunnel on this path.
        "-o",
        "ServerAliveInterval=10",
        "-o",
        "ServerAliveCountMax=3",
    ]


def ssh_command(
    target: SshTarget,
    known_hosts: Path,
    trust: HostKeyTrust,
    remote: str,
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
