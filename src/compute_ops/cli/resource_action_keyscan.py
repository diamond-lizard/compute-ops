#!/usr/bin/env python3
# Imported by compute_ops.cli.resource_action_host_key to observe an endpoint.
"""Read the public host key an endpoint presents, without logging in."""

from typing import TYPE_CHECKING

from compute_ops.core.endpoint_syntax import checked_host, checked_port
from compute_ops.types import UnverifiedPinError

if TYPE_CHECKING:
    from compute_ops.core.command_runner import CommandRunner

KEY_TYPES = ("ed25519", "ecdsa", "rsa")
"""Tried in the order ssh itself prefers, so one record is returned."""


def scanned_key(run: CommandRunner, host: str, port: int) -> bytes:
    """Return the known-hosts lines of the first key type the endpoint presents."""
    name, number = checked_host(host), str(checked_port(port))
    for key_type in KEY_TYPES:
        command = ["ssh-keyscan", "-T", "10", "-t", key_type, "-p", number, name]
        found = run(command).stdout.splitlines()
        lines = [line for line in found if line and not line.startswith("#")]
        if lines:
            return "".join(f"{line}\n" for line in lines).encode()
    message = f"{name}:{number} presented no host key to ssh-keyscan"
    raise UnverifiedPinError(message)
