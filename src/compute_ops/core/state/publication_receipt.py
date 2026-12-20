#!/usr/bin/env python3
# Encode the independent active marker and root switch witness.
"""A switch into an absent namespace must not erase evidence of prior loss."""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Final

from compute_ops.core.state.schema import StateError

LIMIT: Final = 256
_MARKER: Final = b"compute-ops active 1 "
_ROOT: Final = b"compute-ops publication 1 "
_ID: Final = re.compile(r"[0-9a-f]{12}4[0-9a-f]{3}[89ab][0-9a-f]{15}")


def identity(value: str) -> str:
    """Require a canonical UUID4, never a path component from arbitrary text."""
    if not _ID.fullmatch(value):
        message = "Invalid installation or stage identity"
        raise StateError(message)
    return value


def marker(value: str) -> bytes:
    """Encode only the installation identity, never mutable database facts."""
    return _MARKER + identity(value).encode("ascii") + b"\n"


def _payload(data: bytes, prefix: bytes) -> str:
    valid = data.startswith(prefix) and data.endswith(b"\n")
    if not valid or len(data) > LIMIT or not data.isascii():
        message = "Invalid or unsupported layout metadata"
        raise StateError(message)
    return data[len(prefix) : -1].decode("ascii")


def parse_marker(data: bytes) -> str:
    """Recognise a managed tree independently of its SQLite database."""
    return identity(_payload(data, _MARKER))


class Phase(StrEnum):
    """Persist the distinction between proposed and observed switch effects."""

    PREPARED = "prepared"
    SWITCHED = "switched"


@dataclass(frozen=True, slots=True)
class Stable:
    """Witness the last independently verified installation."""

    current: str

    def encode(self) -> bytes:
        """Serialize the stable receipt."""
        return _ROOT + f"stable {identity(self.current)}\n".encode("ascii")


@dataclass(frozen=True, slots=True)
class Switch:
    """Retain the prior witness even when there was no outgoing tree."""

    phase: Phase
    prior: str | None
    outgoing: str | None
    incoming: str
    token: str
    seal: str

    def encode(self) -> bytes:
        """Reject inconsistent predecessors and malformed commitments."""
        old = "never" if self.prior is None else identity(self.prior)
        active = "absent" if self.outgoing is None else identity(self.outgoing)
        new, token = identity(self.incoming), identity(self.token)
        valid = self.outgoing in (None, self.prior) and new != old
        if not valid or not re.fullmatch(r"[0-9a-f]{64}", self.seal):
            message = "Invalid publication identities or seal"
            raise StateError(message)
        fields = f"{self.phase.value} {old} {active} {new} {token} {self.seal}\n"
        return _ROOT + fields.encode("ascii")


def parse_receipt(data: bytes) -> Stable | Switch:
    """Accept only the exact canonical line format for this layout version."""
    match _payload(data, _ROOT).split(" "):
        case ["stable", value]:
            return Stable(identity(value))
        case [("prepared" | "switched") as step, old, active, new, token, seal]:
            prior = None if old == "never" else old
            source = None if active == "absent" else active
            receipt = Switch(Phase(step), prior, source, new, token, seal)
            receipt.encode()
            return receipt
    message = "Invalid publication receipt"
    raise StateError(message)
