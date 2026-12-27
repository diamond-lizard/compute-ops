#!/usr/bin/env python3
# Read the current installation's recovery gate in one guarded snapshot.
"""No writer is needed. An interrupted publication is judged by names alone."""

import sqlite3
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.installation_probe import inspect_installation
from compute_ops.core.state.layout import Status
from compute_ops.core.state.layout_entries import STAGE
from compute_ops.core.state.publication_receipt import Phase, Switch
from compute_ops.core.state.recovery import pending_recovery, recovery_completed
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.recovery import Recovery


@dataclass(frozen=True, slots=True)
class Gate:
    """The current installation and whether its recovery is pending or finished."""

    installation_id: str
    pending: Recovery | None
    completed: bool


@dataclass(frozen=True, slots=True)
class Evidence:
    """What the layout proves when the database cannot be read.

    Neither field set means it cannot be determined whether a restore is installed.
    """

    absent: bool = False
    disposal: str | None = None


def publication_evidence(root: Path) -> Evidence:
    """Prove absence or a switched restore; never finish or read a publication.

    A switch with a prior installation can only be a restoration, and its gate
    cannot have been lifted while normal access is still refused.
    """
    try:
        layout = inspect_installation(root).layout
    except StateError:
        return Evidence()
    if layout.status is Status.ABSENT:
        return Evidence(absent=True)
    match layout.receipt:
        case Switch(phase=Phase.SWITCHED, prior=str(), incoming=new, token=token) if (
            layout.active == new and layout.stage in (None, token)
        ):
            note = (
                f"Installation {new} is published but unfinished; inspect "
                f"{root / (STAGE + token)} before resuming"
            )
            return Evidence(disposal=note)
    return Evidence()


def read_gate(root: Path) -> Gate:
    """Read identity, pending recovery and completion together."""
    try:
        with installation(root) as tree, snapshot(tree) as db:
            current = stamp(db).installation_id
            return Gate(current, pending_recovery(db), recovery_completed(db))
    except sqlite3.Error as error:
        message = "Cannot read the recovery gate; check locks, WAL access and integrity"
        raise StateError(message) from error
