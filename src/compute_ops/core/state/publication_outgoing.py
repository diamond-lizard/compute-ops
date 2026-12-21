#!/usr/bin/env python3
# Recheck the outgoing active tree of a destination by stamp or by metadata.
"""A readable tree is reread through its guarded grant; a blind one never is."""

from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.publication_check import verify_outgoing
from compute_ops.core.state.publication_disposal import check_disposal
from compute_ops.core.state.publication_tree import pin
from compute_ops.core.state.restore_witness import Uninspected, observe
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from compute_ops.core.state.publication_io import Publication
    from compute_ops.core.state.transactions import Stamp


def _stamped(job: Publication, inode: tuple[int, int] | None, active: Stamp) -> None:
    with ExitStack() as stack:
        tree = pin(stack, job, "active")
        if inode is None:
            message = "Missing outgoing directory identity"
            raise StateError(message)
        tree.require_inode(inode)
        check_disposal(tree)
    verify_outgoing(job, active)


def _blind(job: Publication, witnessed: Uninspected) -> None:
    """Recheck the acknowledged tree by metadata only; the database stays unread.

    One pinned grant serves the marker, disposal and mount guards, the active
    directory identity and the fresh observation, all compared exactly.
    """
    with ExitStack() as stack:
        tree = pin(stack, job, "active")
        tree.require_marker(witnessed.installation_id)
        check_disposal(tree)
        found = Uninspected(
            witnessed.installation_id,
            directory_identity(tree.fd),
            observe(tree.path, tree.fd, job.protected.exclude),
        )
    if found != witnessed:
        message = "Destination changed after acknowledgement; repeat inspection"
        raise StateError(message)


def check_outgoing(
    job: Publication,
    inode: tuple[int, int] | None,
    active: Stamp | None,
    uninspected: Uninspected | None,
) -> None:
    """Recheck the outgoing tree, if any, against its stamp or acknowledged witness."""
    if uninspected is not None:
        _blind(job, uninspected)
    elif active is not None:
        _stamped(job, inode, active)
