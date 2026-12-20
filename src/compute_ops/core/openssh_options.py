"""The options every ssh and scp invocation carries, and why each is there.

``IdentitiesOnly`` offers only the configured key and ``BatchMode`` never asks.
Only a new rental's probe may accept a new host key. No ssh_config is read, every
setting that could redirect or share a connection is pinned off, and the port is
an option. The destination and known-hosts path must each be one literal token.
"""

import os
import re
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import checked_host, checked_port
from compute_ops.core.state.pin_path_rules import require_plain_path
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.unverified_pin import UnverifiedPinError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget

SSH_COMMAND = "ssh"
SCP_COMMAND = "scp"
CONNECT_TIMEOUT_SECONDS = 10
_USER = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
# Other sources of trust, switched off so only the pinned file decides.
OTHER_KEY_SOURCES = (
    "GlobalKnownHostsFile=none",
    "KnownHostsCommand=none",
    "UpdateHostKeys=no",
)
NO_REINTERPRETATION = (
    "ProxyCommand=none",
    "ProxyJump=none",
    "CanonicalizeHostname=no",
    "ControlMaster=no",
    "ControlPath=none",
    "HashKnownHosts=no",
    "CheckHostIP=no",
    "VerifyHostKeyDNS=no",
    "IdentityAgent=none",
    "ClearAllForwardings=yes",
)


class HostKeyTrust(StrEnum):
    """How a connection treats the key the host presents."""

    BOOTSTRAP = "accept-new"
    PINNED = "yes"


def connection_options(
    target: SshTarget, known_hosts: Path, trust: HostKeyTrust
) -> list[str]:
    """Return the options for one connection, refusing any token ssh could misread."""
    checked_host(target.host)
    checked_port(target.port)
    if not _USER.fullmatch(target.user):
        message = f"Refusing an ambiguous account name: {target.user!r}"
        raise UnverifiedPinError(message)
    require_plain_path(str(known_hosts), PinSlotError)
    settings = (
        "IdentitiesOnly=yes",
        "PasswordAuthentication=no",
        "BatchMode=yes",
        f"UserKnownHostsFile={known_hosts}",
        f"StrictHostKeyChecking={trust.value}",
        *OTHER_KEY_SOURCES,
        f"Port={target.port}",
        f"ConnectTimeout={CONNECT_TIMEOUT_SECONDS}",
        # A silent peer is declared dead after 30 s; all of this is safe to re-run.
        "ServerAliveInterval=10",
        "ServerAliveCountMax=3",
        *NO_REINTERPRETATION,
    )
    return [
        "-F",
        os.devnull,
        "-i",
        str(target.private_key_path),
        *(arg for value in settings for arg in ("-o", value)),
    ]


def ssh_command(
    target: SshTarget,
    known_hosts: Path,
    trust: HostKeyTrust,
    remote: str | None = None,
) -> list[str]:
    """Return the command that reaches an instance, or runs ``remote`` on it."""
    options = connection_options(target, known_hosts, trust)
    command = [SSH_COMMAND, *options, target.destination]
    return command if remote is None else [*command, remote]
