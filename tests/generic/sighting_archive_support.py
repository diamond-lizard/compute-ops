#!/usr/bin/env python3
# Build installations whose only proof of a provider read is in archived rows.
"""Every row is written and archived by production paths, never by SQL."""

from typing import TYPE_CHECKING

from destroy_answers import DELETED, EMPTY, LIVE
from destroy_records import instance
from destroy_support import destroy_instance, site
from fake_transport import ScriptedTransport
from port_support import forget_absent
from recovery_site_checks import complete
from sighting_evidence_support import retained
from sighting_pin_support import bootstrapped

from compute_ops.core.state.connections import connection
from compute_ops.core.state.history import archive
from compute_ops.core.state.history_eligibility import candidates
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from sighting_evidence_support import Build

    from compute_ops.core.state.locks import WriterLock


def _eligible(owner: WriterLock) -> tuple[str, ...]:
    with installation(owner.root, owner) as tree, connection(tree.path, tree) as db:
        return candidates(db)


def _move(owner: WriterLock, op_id: str) -> None:
    stamp = local_evidence(owner.root).observed
    with installation(owner.root, owner) as tree, connection(tree.path, tree) as db:
        archive(db, stamp, op_id, 5000)


def _archive(place: Site) -> Site:
    """Archive every terminal operation; at least one must be eligible."""
    with writer(place.bound.root) as owner:
        found = _eligible(owner)
        assert found
        for op_id in found:
            _move(owner, op_id)
    return place


def _history_readiness(parent: Path) -> Site:
    """Forget a bootstrapped instance, then archive its rental."""
    place = bootstrapped(parent)
    forget_absent(place, ResourceKind.INSTANCE, "9")
    return _archive(place)


def _history_deletion(parent: Path) -> Site:
    """Destroy an instance after a live read, then archive the operations."""
    place = site(parent)
    instance(place, unseen=True)
    destroy_instance(place, ScriptedTransport([LIVE, DELETED, EMPTY]))
    return _archive(place)


def _history_retained(parent: Path) -> Site:
    """Retain a restored instance, finish recovery, forget it and archive."""
    place = retained(parent)
    complete(place)
    forget_absent(place, ResourceKind.INSTANCE, "9")
    return _archive(place)


ARCHIVED: tuple[Build, ...] = (_history_readiness, _history_deletion, _history_retained)
