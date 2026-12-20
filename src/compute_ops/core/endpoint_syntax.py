#!/usr/bin/env python3
# Reject ambiguous SSH endpoint spellings.
"""Unambiguous host and port spelling for an endpoint ssh will be pointed at.

A host is one literal lowercase DNS or IPv4 token and a port is a decimal
number in range. Anything that could be read as an option, a list, a pattern,
a user, a bracketed address or a second port is refused, never normalised.
"""

import re

from compute_ops.core.unverified_pin import UnverifiedPinError

_HOST = re.compile(r"[a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?")
_PORT = re.compile(r"[1-9][0-9]{0,4}")
MAX_PORT = 65535


def checked_host(host: object) -> str:
    """Return the host only if it is one literal token."""
    if not isinstance(host, str) or not _HOST.fullmatch(host):
        message = f"Refusing an ambiguous host name: {host!r}"
        raise UnverifiedPinError(message)
    return host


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
