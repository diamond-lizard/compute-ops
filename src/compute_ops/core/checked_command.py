#!/usr/bin/env python3
# Build strict SSH arguments without relying on ambient configuration.
"""The ssh command for a connection whose pin was proven at the moment of use.

It differs from the ordinary pinned command in one way only: nothing outside
the command line may reinterpret the endpoint or the trust. No ssh_config is
read, and every setting that could redirect, alias, canonicalise or share a
connection is pinned off explicitly.
"""

import os
from typing import TYPE_CHECKING

from compute_ops.core.openssh_options import (
    SSH_COMMAND,
    HostKeyTrust,
    connection_options,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget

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


def checked_options(target: SshTarget, known_hosts: Path) -> list[str]:
    """Return the options that pin trust and bar every reinterpretation.

    Shared by the runner's argument list and the commands shown to an operator.
    """
    options = connection_options(target, known_hosts, HostKeyTrust.PINNED)
    return [
        "-F",
        os.devnull,
        *options,
        *(arg for value in NO_REINTERPRETATION for arg in ("-o", value)),
    ]


def checked_command(target: SshTarget, known_hosts: Path, remote: str) -> list[str]:
    """Return the whole strict command, as a list, for a runner to execute."""
    return [
        SSH_COMMAND,
        *checked_options(target, known_hosts),
        "-p",
        str(target.port),
        target.destination,
        remote,
    ]
