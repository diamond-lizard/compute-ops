#!/usr/bin/env python3
# Open one explicitly requested resolution against the installed snapshot.
"""Commit a sanitized action summary together with each local recovery change."""

from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.recovery import require_recovery
from compute_ops.core.state.transactions import Stamp, transaction
from compute_ops.core.state.values import checked_integer, require_enum
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from compute_ops.providers.base.verified_account import VerifiedAccount


class Action(StrEnum):
    """Recovery actions cannot include new spending or automatic cleanup."""

    ADOPT = "adopt"
    RETAIN = "retain"
    PIN = "pin"
    FORGET = "forget"
    RELEASE = "release"
    AUTHORIZE = "authorize"
    REAUTHORIZE = "reauthorize"
    CHARGE = "charge"
    OUTCOME = "outcome"
    DISPOSE = "dispose"


@dataclass(frozen=True, slots=True, kw_only=True)
class Resolution:
    """Identifiers are evidence and survive record removal and archival."""

    action: Action
    kind: ResourceKind
    at: int
    native_id: str | None = None
    attempt_id: str | None = None
    op_id: str | None = None


def _record(
    db: sqlite3.Connection,
    expected: Stamp,
    provider: str,
    resolution: Resolution,
) -> None:
    db.execute(
        "INSERT INTO restoration_action (installation_id, revision, action, provider, "
        "kind, native_id, attempt_id, op_id, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            expected.installation_id,
            expected.revision + 1,
            resolution.action.value,
            provider,
            resolution.kind.value,
            resolution.native_id,
            resolution.attempt_id,
            resolution.op_id,
            checked_integer(resolution.at),
        ),
    )


@contextmanager
def repair(
    db: sqlite3.Connection,
    expected: Stamp,
    proof: VerifiedAccount,
    resolution: Resolution,
) -> Iterator[None]:
    """Apply an approved repair without rebinding or completing recovery."""
    require_enum(resolution.action, Action)
    require_enum(resolution.kind, ResourceKind)
    with transaction(db, expected):
        require_recovery(db)
        verify_account(db, proof)
        before = db.total_changes
        yield
        if db.total_changes != before:
            _record(db, expected, proof.provider, resolution)
