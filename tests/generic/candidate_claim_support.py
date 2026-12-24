#!/usr/bin/env python3
# Confirm one attempt with an ID, forget it, then leave a second with it unproven.
"""Both rentals are real; only provider answers and the operator are scripted."""

from typing import TYPE_CHECKING

from destroy_answers import EMPTY
from destroy_records import instance
from forget_support import answered, forget
from operation_support import start, update
from state_fixtures import viewed
from state_support import ACCOUNT

from compute_ops.core.state.attempts import mark_unclear, read_attempt
from compute_ops.core.state.connections import connection
from compute_ops.core.state.history import archive
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.state.attempts import Attempt


def archive_operation(root: Path, op_id: str) -> None:
    """Move one finished operation to history under a real writer."""
    with writer(root) as owner:
        expected = local_evidence(root).observed
        with installation(root, owner) as tree, connection(tree.path, tree) as db:
            archive(db, expected, op_id, 50)


def stored(root: Path, attempt_id: str) -> Attempt:
    """Read one live attempt from a fresh snapshot."""
    with viewed(root) as db:
        return read_attempt(db, attempt_id)


def owner_of_77(place: Site, *, archived: bool = False, unseen: bool = False) -> str:
    """Confirm a rental as instance 77, forget it and return its attempt ID."""
    found = instance(place, "77", unseen=unseen)
    forget(place, ResourceKind.INSTANCE, 77, EMPTY, EMPTY, confirmation=answered())
    attempt_id = found.attempt_id
    assert attempt_id is not None
    if archived:
        op_id = stored(place.bound.root, attempt_id).op_id
        archive_operation(place.bound.root, op_id)
    return attempt_id


def pending_with_77(root: Path) -> Attempt:
    """Leave a new rental unclear with the unproven candidate 77."""
    with writer(root) as owner:
        attempt = start(owner)
    with writer(root) as owner, update(owner) as db:
        mark_unclear(db, ACCOUNT, attempt.attempt_id, 3, "77")
    return stored(root, attempt.attempt_id)
