#!/usr/bin/env python3
# Supply verified observations at the boundary between local files and SQLite.
"""Bind host-key evidence to an exact instance, slot, endpoint and write origin."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.values import checked_integer
from compute_ops.providers.base.identity import ResourceId, nonempty_text

if TYPE_CHECKING:
    from compute_ops.core.state.transactions import Stamp


class PinSource(StrEnum):
    """Only original bootstrap can contribute to historical readiness."""

    BOOTSTRAP = "bootstrap"
    INDEPENDENT = "independent"


@dataclass(frozen=True, slots=True)
class PinTarget:
    """Identity of the qualified instance, local reservation and SSH endpoint."""

    instance: ResourceId
    slot: int
    endpoint: str

    def __post_init__(self) -> None:
        """Reject absent endpoints and invalid slot numbers."""
        checked_integer(self.slot, minimum=1)
        nonempty_text(self.endpoint, "SSH endpoint")


@dataclass(frozen=True, slots=True)
class PinFile:
    """Verified file contents or confirmed absence (None), never a failed lookup."""

    target: PinTarget
    fingerprint: str | None

    def __post_init__(self) -> None:
        """Distinguish verified absence from an unreadable or empty fingerprint."""
        if self.fingerprint is not None:
            nonempty_text(self.fingerprint, "fingerprint")


@dataclass(frozen=True, slots=True)
class PinRequest:
    """Original rental bootstrap or independent consent for a verified fingerprint."""

    target: PinTarget
    attempt_id: str | None = None
    expected_fingerprint: str | None = None

    def __post_init__(self) -> None:
        """Require exactly one source of authority for the pending file change."""
        if (self.attempt_id is None) == (self.expected_fingerprint is None):
            message = "Supply either a bootstrap attempt or an independent fingerprint"
            raise ValueError(message)
        nonempty_text(self.attempt_id or self.expected_fingerprint, "pin evidence")

    @property
    def source(self) -> PinSource:
        """Derive the write origin from its mutually exclusive evidence."""
        if self.attempt_id is not None:
            return PinSource.BOOTSTRAP
        return PinSource.INDEPENDENT


@dataclass(frozen=True, slots=True)
class PendingPin:
    """The exact intent observed before filesystem work, scoped to one installation."""

    request: PinRequest
    started_at: int
    issued: Stamp
