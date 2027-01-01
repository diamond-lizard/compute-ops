#!/usr/bin/env python3
# Tell an expected refusal from an error which means damaged or lost state.
"""A refusal is counted; anything which reports corruption fails the run."""

import sqlite3
from typing import TYPE_CHECKING

from compute_ops.core.adoption_types import AdoptionDeclinedError
from compute_ops.core.confirmation import ConfirmationRequiredError
from compute_ops.core.deletion_port import PresenceUnknownError, RefusedError
from compute_ops.core.destroy_gone import TargetGoneError, UnseenPendingError
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.destruction import DestructionDeclinedError
from compute_ops.core.forgetting import RecordsContradictError
from compute_ops.core.state.backup_snapshot_evidence import SnapshotMismatchError
from compute_ops.core.state.damaged_record import DamagedRecordError
from compute_ops.core.state.history import ArchiveError
from compute_ops.core.state.instance_choice import AmbiguousRecordsError
from compute_ops.core.state.locks import WriterBusyError
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.publication_restart import DisposalPendingError
from compute_ops.core.state.publication_switch import UncertainPublicationError
from compute_ops.core.state.resource_conflict import ResourceConflictError
from compute_ops.core.state.schema import StateError
from compute_ops.core.unsaved_create import UnsavedCreateError

if TYPE_CHECKING:
    from model_site import Site

# What the product may answer instead of acting; anything else is a failure.
REFUSALS = (
    StateError,
    TargetGoneError,
    UnseenPendingError,
    AcknowledgedError,
    PresenceUnknownError,
    RefusedError,
    ConfirmationRequiredError,
    DestructionDeclinedError,
    AdoptionDeclinedError,
)
# Subtypes of StateError which no sequence here may legitimately meet.
BROKEN = (
    DamagedRecordError,
    UncertainPublicationError,
    SnapshotMismatchError,
    ArchiveError,
    UnsavedCreateError,
    AmbiguousRecordsError,
    RecordsContradictError,
    ResourceConflictError,
    PinSlotError,
    DisposalPendingError,
    WriterBusyError,
)


def refused(site: Site, action: str, error: Exception) -> None:
    """Count a refusal, or raise it again where it reports damage."""
    cause: BaseException | None = error
    while cause is not None and not isinstance(cause, sqlite3.Error):
        cause = cause.__cause__ or cause.__context__
    if cause is not None or isinstance(error, BROKEN):
        raise error
    site.note(f"{action} refused")
    site.note(f"refusal {type(error).__name__}")
