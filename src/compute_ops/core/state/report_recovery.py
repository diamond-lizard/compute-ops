#!/usr/bin/env python3
# Diagnose what one instance's recorded host-key evidence amounts to, read-only.
"""Missing, pending, conflicting, ordinary and carried evidence stay distinct."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.pins import HostKey, host_key, pending_pin
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.transactions import stamp
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3

    from compute_ops.core.state.pin_evidence import PinFile, PinTarget
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


class PinState(StrEnum):
    """Which kind of evidence a slot holds; only ``missing`` invites a first key."""

    MISSING = "missing"
    PENDING = "pending"
    CONFLICT = "conflict"
    ORDINARY = "ordinary"
    CARRIED = "carried"


@dataclass(frozen=True, slots=True)
class PinDiagnosis:
    """A pin's state and the saved record it was judged against, if any."""

    state: PinState
    saved: HostKey | None


MISSING_PIN = PinDiagnosis(PinState.MISSING, None)


def _settled(
    db: sqlite3.Connection, observed: PinFile | None, saved: HostKey | None
) -> PinState:
    """Judge the file against the record when no write is outstanding.

    No record and a verified-empty file is a missing pin. A key nobody recorded,
    an unreadable file or a file that disagrees with the record is a conflict.
    """
    if saved is None:
        quiet = observed is not None and observed.fingerprint is None
        return PinState.MISSING if quiet else PinState.CONFLICT
    if observed is None or saved.file != observed:
        return PinState.CONFLICT
    mine = saved.issued.installation_id == stamp(db).installation_id
    return PinState.ORDINARY if mine else PinState.CARRIED


def diagnose(
    db: sqlite3.Connection,
    proof: VerifiedAccount,
    current: PinTarget,
    observed: PinFile | None,
) -> PinDiagnosis:
    """Say what the pin of one recorded instance at one endpoint amounts to.

    ``observed`` is None when the file could not be read safely. Nothing here
    trusts, writes or contacts anything; the verdict is only as current as the
    snapshot and the file read it was judged on.
    """
    verify_account(db, proof)
    instance = recorded(db, current.instance, ResourceKind.INSTANCE)
    foreign = current.instance.provider != proof.provider or (
        observed is not None and observed.target != current
    )
    if foreign or instance is None or instance.slot != current.slot:
        return PinDiagnosis(PinState.CONFLICT, None)
    saved = host_key(db, current.slot)
    if pending_pin(db, current.slot) is not None:
        return PinDiagnosis(PinState.PENDING, saved)
    return PinDiagnosis(_settled(db, observed, saved), saved)


def saved_key(db: sqlite3.Connection, instance: ResourceId) -> HostKey | None:
    """Return the recorded instance's saved key, at whatever endpoint it names."""
    found = recorded(db, instance, ResourceKind.INSTANCE)
    return None if found is None or found.slot is None else host_key(db, found.slot)
