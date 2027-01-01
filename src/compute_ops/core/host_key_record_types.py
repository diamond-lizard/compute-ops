#!/usr/bin/env python3
# Name what recording a host key is given by its caller and what it reports.
"""Everything is supplied by the caller; nothing here discovers a key or a client."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Listed:
    """Where the provider says the instance is, and the label it lists, if any."""

    endpoint: tuple[str, int]
    label: str | None


class HostKeyPort(Protocol):
    """Read-only provider and endpoint evidence; it can log in to nothing."""

    def listed(self, instance: ResourceId, proof: VerifiedAccount) -> Listed:
        """Return the exact endpoint and the label the provider reports now."""
        ...

    def record(self, endpoint: tuple[str, int], expected: str) -> bytes:
        """Return the one exact record the endpoint presents, proven to be ``expected``.

        The expectation never comes from the observation; anything else refuses.
        """
        ...


@dataclass(frozen=True, slots=True)
class RecordRequest:
    """The recorded instance, the independently verified key and any key it moves.

    ``replaces`` names the fingerprint of a pin recorded for another endpoint; it
    is required, and must match, to move that pin to the endpoint in use now.
    """

    instance: ResourceId
    expected: str
    replaces: str | None = None


@dataclass(frozen=True, slots=True)
class HostKeyRecording:
    """The state, the read-only port, a trusted fingerprint reader and the consent."""

    access: StateAccess
    port: HostKeyPort
    reader: Reader
    confirmation: Confirmation


@dataclass(frozen=True, slots=True)
class Shown:
    """The provider facts the operator was shown, rechecked after the answer."""

    proof: VerifiedAccount
    listed: Listed
    record: bytes


class Recorded(StrEnum):
    """Whether a key was recorded where none was, or moved from another endpoint."""

    FIRST = "first"
    MOVED = "moved"
    REPLACED = "replaced"


@dataclass(frozen=True, slots=True)
class RecordOutcome:
    """What was recorded, whether a restored pin was moved, and the gate's state."""

    endpoint: str
    expected: str
    kind: Recorded
    replaced: str | None
    restored: bool
    recovery_pending: bool
