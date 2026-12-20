#!/usr/bin/env python3
# Build isolated installation changes for make pytest, never publish any files.
"""Simulate the storage boundary on a disposable SQLite staging database."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from state_support import ACCOUNT, observed

from compute_ops.core.state.connections import connection
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.recovery import Recovery, RestoreReceipt, require_recovery
from compute_ops.core.state.recovery_assessment import Assessment
from compute_ops.core.state.recovery_progress import Action, Resolution, repair
from compute_ops.core.state.restoration import stage_recovery

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Iterator

    from deletion_support import Ledger

    from compute_ops.core.state.deletion_types import TargetCheck


def install(ledger: Ledger) -> Recovery:
    """Stage an already validated input and close the writer before inspection."""
    expected = observed(ledger.path)
    with connection(ledger.path, ledger.owner) as db:
        return stage_recovery(db, expected, RestoreReceipt("snapshot", 100))


def assessment(ledger: Ledger, *findings: str) -> Assessment:
    """Supply complete inventory evidence for the one configured test provider."""
    with snapshot(ledger.path) as db:
        current = require_recovery(db).current
    return Assessment(
        observed=current,
        configured=frozenset({ACCOUNT.provider}),
        accounts=(ACCOUNT,),
        complete=True,
        blockers=frozenset(),
        findings=frozenset(findings),
    )


@contextmanager
def resolution(
    ledger: Ledger,
    action: Action,
    target: TargetCheck,
) -> Iterator[sqlite3.Connection]:
    """Apply one recovery decision on a new connection with an audit summary."""
    evidence = Resolution(
        action=action,
        kind=target.kind,
        native_id=target.identity.native_id,
        at=120,
    )
    expected = observed(ledger.path)
    with (
        connection(ledger.path, ledger.owner) as db,
        repair(db, expected, ACCOUNT, evidence),
    ):
        yield db
