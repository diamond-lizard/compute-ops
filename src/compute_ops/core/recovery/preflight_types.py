#!/usr/bin/env python3
# Describe what one state tree holds that a restoration could discard.
"""Readable facts stay beside the gaps that limit them; nothing is inferred."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.recovery.preflight_gap_types import GapReason, InspectionGap
    from compute_ops.core.state.attempts import Attempt, AttemptStatus
    from compute_ops.core.state.layout import Status
    from compute_ops.core.state.recovery import Recovery
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceId, ResourceKind


class VolumeAttachment(StrEnum):
    """How a rental was linked to storage; no link has no member."""

    EXISTING = "existing"
    FRESH = "fresh"


@dataclass(frozen=True, slots=True, kw_only=True)
class VolumeLink:
    """The storage an instance attempt was linked to, with any fresh attempt."""

    mode: VolumeAttachment
    volume: ResourceId | None
    fresh: Attempt | None


@dataclass(frozen=True, slots=True, kw_only=True)
class CreateExposure:
    """One unresolved or unseen creation with the account it was sent to."""

    account: str
    attempt: Attempt
    volume: VolumeLink | None


@dataclass(frozen=True, slots=True, kw_only=True)
class UnreadableCreate:
    """A known unresolved or unseen attempt whose terms or link could not be read.

    Other fields are None if even the attempt row failed; it never matches by ID.
    """

    attempt_id: str
    provider: str | None
    kind: ResourceKind | None
    label: str | None
    status: AttemptStatus | None
    reason: GapReason
    result_id: str | None = None


@dataclass(frozen=True, slots=True, kw_only=True)
class DeleteExposure:
    """A dispatched volume delete unresolved even if retired; no account if unbound."""

    account: str | None
    identity: ResourceId
    delete_id: str
    ordinal: int


@dataclass(frozen=True, slots=True, kw_only=True)
class ResourceTerms:
    """A resource and its creating attempt's quote; None for a manual record."""

    resource: Resource
    quote: Quote | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Exposure:
    """Everything readable from one tree, plus every part that was not."""

    bindings: tuple[tuple[str, str], ...]
    creates: tuple[CreateExposure, ...]
    unreadable_creates: tuple[UnreadableCreate, ...]
    volume_deletes: tuple[DeleteExposure, ...]
    resources: tuple[Resource, ...]
    charges: tuple[ResourceTerms, ...]
    recovery: Recovery | None
    gaps: tuple[InspectionGap, ...]
    stamp: Stamp | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Outgoing:
    """The namespace verdict, kept apart from what the database could show."""

    status: Status
    exposure: Exposure
