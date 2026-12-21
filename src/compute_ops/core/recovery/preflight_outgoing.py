#!/usr/bin/env python3
# Inspect the outgoing tree under the caller's writer with one short guard.
"""Namespace refusals stay errors; only database read faults become gaps."""

import sqlite3
from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.recovery.preflight_evidence import capture_exposure
from compute_ops.core.recovery.preflight_gap_types import (
    GapReason,
    GapSection,
    InspectionGap,
)
from compute_ops.core.recovery.preflight_gaps import Gaps, unseen
from compute_ops.core.recovery.preflight_types import Exposure, Outgoing
from compute_ops.core.state.connections import connection
from compute_ops.core.state.installation import guarded_installation
from compute_ops.core.state.installation_files import DATABASE
from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import has_guard
from compute_ops.core.state.layout import Status, inspect_layout
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import atomic

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.installation_access import Installation
    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.locks import WriterLock


def _database(tree: Installation, path: Path) -> Exposure:
    """Open the managed database; only failures to open or begin become gaps."""
    with ExitStack() as stack:
        try:
            db = stack.enter_context(connection(tree))
            stack.enter_context(atomic(db, write=False))
        except (StateError, OSError, sqlite3.Error) as error:
            gaps = Gaps(path)
            gaps.add(GapSection.DATABASE, error)
            return unseen(tuple(gaps.found))
        return capture_exposure(db, path)


def _guarded(guard: Guard, root: Path) -> Outgoing:
    status = inspect_layout(guard).status
    if status is Status.INTERRUPTED:
        message = f"Interrupted publication at {root}; inspect before proceeding"
        raise StateError(message)
    if status is Status.ABSENT:
        return Outgoing(status=status, exposure=unseen())
    active = root / "active"
    if status is Status.LOST:
        gap = InspectionGap(
            path=active,
            section=GapSection.NAMESPACE,
            reason=GapReason.LOST_ACTIVE,
            subject=None,
        )
        return Outgoing(status=status, exposure=unseen((gap,)))
    with guarded_installation(guard) as tree:
        return Outgoing(status=status, exposure=_database(tree, active / DATABASE))


def capture_outgoing(owner: WriterLock) -> Outgoing:
    """Capture the outgoing tree; the caller holds ``owner`` and no guard.

    ABSENT is an untouched root with no recorded evidence. LOST reports one
    namespace gap. An interrupted publication, a symlink, an unrecognised
    ``active`` and any guard or ownership failure raise ``StateError``.
    """
    root = owner.root
    owner.require_root(root)
    try:
        if not has_guard(root):
            return Outgoing(status=Status.ABSENT, exposure=unseen())
        with installation_guard(root) as guard:
            return _guarded(guard, root)
    except OSError as error:
        message = f"Cannot inspect installation at {root}; check access and layout"
        raise StateError(message) from error
