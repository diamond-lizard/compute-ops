#!/usr/bin/env python3
# Compare SSH public-key material independently of provider response formatting.
"""No lookup except a valid complete observation can prove missing registration."""

from base64 import b64decode, b64encode
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence


def key_material(text: str) -> str:
    """Return the OpenSSH key type and body, ignoring the trailing comment."""
    message = "expected an OpenSSH public key"
    try:
        name, encoded, *_ = text.split(maxsplit=2)
        kind = name.encode("ascii")
        blob = b64decode(encoded, validate=True)
    except ValueError:
        raise ValueError(message) from None
    header_end = 4 + len(kind)
    if len(blob) <= header_end or not blob.startswith(len(kind).to_bytes(4) + kind):
        raise ValueError(message)
    return f"{name} {b64encode(blob).decode('ascii')}"


def registration_matches(key: str, read_keys: Callable[[], Sequence[str]]) -> bool:
    """Verify the configured key against every row of a complete key observation."""
    wanted = key_material(key)
    found = False
    for registered in read_keys():
        found |= key_material(registered) == wanted
    return found
