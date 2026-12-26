#!/usr/bin/env python3
# Reject ambiguous SSH endpoint spellings.
"""Unambiguous host, port and user spelling for an endpoint ssh is pointed at.

A host is one literal lowercase DNS or IPv4 token, a port is a decimal number
in range and a user is one short lowercase account name. Anything that could be
read as an option, a list, a pattern, a bracketed address, a second user or a
second port is refused, never normalised.
"""

import re

from compute_ops.core.unverified_pin import UnverifiedPinError

_HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
_PORT = re.compile(r"[1-9][0-9]{0,4}")
_USER = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
MAX_PORT = 65535


def checked_host(host: object) -> str:
    """Return the host only if it is one literal token."""
    if not isinstance(host, str) or not _HOST.fullmatch(host):
        message = f"Refusing an ambiguous host name: {host!r}"
        raise UnverifiedPinError(message)
    return host


def checked_user(user: object) -> str:
    """Return the user only if it is one literal account name."""
    if not isinstance(user, str) or not _USER.fullmatch(user):
        message = f"Refusing an ambiguous account name: {user!r}"
        raise UnverifiedPinError(message)
    return user


def checked_port(port: object) -> int:
    """Return the port only if it is a whole number in the TCP range."""
    valid = isinstance(port, int) and not isinstance(port, bool)
    if not valid or not _PORT.fullmatch(str(port)) or int(str(port)) > MAX_PORT:
        message = f"Refusing an unusable port: {port!r}"
        raise UnverifiedPinError(message)
    return int(str(port))


def split_endpoint(endpoint: str) -> tuple[str, int]:
    """Split ``host:port`` exactly once, from the right, validating both parts."""
    host, separator, port = endpoint.rpartition(":")
    if not separator or not _PORT.fullmatch(port):
        message = f"Refusing a malformed recorded endpoint: {endpoint!r}"
        raise UnverifiedPinError(message)
    return checked_host(host), checked_port(int(port))
