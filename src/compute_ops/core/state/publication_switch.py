#!/usr/bin/env python3
# Commit a checked namespace change and resolve it by its durable receipt.
"""Never retry an ambiguous exchange or roll back a verified installation."""

import sqlite3
from contextlib import ExitStack, contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.layout import inspect_layout
from compute_ops.core.state.native_rename import Move
from compute_ops.core.state.publication_restart import DisposalPendingError, reconcile
from compute_ops.core.state.publication_stage import seal
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.publication_receipt import Switch
    from compute_ops.core.state.publication_seal import Evidence
    from compute_ops.core.state.publication_stage import Stage
    from compute_ops.core.state.transactions import Stamp


class UncertainPublicationError(StateError):
    """The caller must inspect the durable mapping before any further action."""


@contextmanager
def confirming(root: Path, *, switched: bool = True) -> Iterator[None]:
    """Cover the whole verification snapshot, including transaction and close."""
    try:
        yield
    except DisposalPendingError:
        raise
    except (StateError, OSError, sqlite3.Error) as error:
        # Before an observed switch retain only the existing I/O uncertainty rule.
        if not switched and not isinstance(error, OSError):
            raise
        reason = "SQLite failure" if isinstance(error, sqlite3.Error) else str(error)
        message = f"Publication uncertain at {root}; inspect before retry: {reason}"
        raise UncertainPublicationError(message) from error


def _ready(job: Publication, stage: Stage, plan: Switch) -> None:
    with ExitStack() as stack:
        tree = pin(stack, job, stage.name)
        tree.require_inode(stage.inode)
        tree.require_marker(plan.incoming)
        if stage.destination.inode is not None:
            pin(stack, job, "active").require_inode(stage.destination.inode)
    layout = inspect_layout(job.guard)
    mapping = layout.receipt, layout.active, layout.stage
    if mapping != (plan, plan.outgoing, plan.token):
        message = "Prepared installation mapping changed before publication"
        raise StateError(message)


def commit_stage(job: Publication, stage: Stage, expected: Evidence) -> Stamp:
    """Seal, recheck and publish only the sibling reserved during this attempt."""
    plan = stage.plan(expected)
    seal(job, stage, plan)
    stage.destination.verify(job, stage.token)
    mode = Move.EXCLUSIVE if plan.outgoing is None else Move.EXCHANGE
    try:
        job.persist(stage.destination.previous, plan)
        _ready(job, stage, plan)
        job.fs.switch(job.guard, stage.name, "active", mode)
        _swapped(job, stage)
    except (StateError, OSError) as error:
        message = f"Publication uncertain at {job.guard.root}; inspect before retry"
        raise UncertainPublicationError(message) from error
    with confirming(job.guard.root):
        installed = reconcile(job, plan)
    if installed is None:
        message = "Switch did not publish the prepared installation"
        raise UncertainPublicationError(message)
    return installed


def _swapped(job: Publication, stage: Stage) -> None:
    with ExitStack() as stack:
        pin(stack, job, "active").require_inode(stage.inode)
        if stage.destination.inode is not None:
            pin(stack, job, stage.name).require_inode(stage.destination.inode)
