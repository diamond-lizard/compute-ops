#!/usr/bin/env python3
# Stage admitted restores into disposable destinations with make pytest.
"""Real guards and backups; the outgoing database is never opened."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from pin_support import fingerprints

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.publication_context import Destination
from compute_ops.core.state.recovery import AccountChange, RestoreReceipt
from compute_ops.core.state.restore_destination import (
    capture_destination,
    describe_uninspected,
)
from compute_ops.core.state.restore_snapshot_identity import (
    Admission,
    snapshot_identity,
)
from compute_ops.core.state.restore_stage import (
    RestoreRequest,
    StagedRestore,
    stage_restore,
)

if TYPE_CHECKING:
    from restore_stage_site import Site
    from restore_verify_support import Fixture

    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.restore_witness import Uninspected
    from compute_ops.providers.base.verified_account import VerifiedAccount


def blind(site: Site) -> tuple[Destination, Uninspected]:
    """Describe the tree, then capture exactly that acknowledged observation."""
    with installation_guard(site.root, exclusive=site.owner, prepare=True) as guard:
        seen = describe_uninspected(guard)
        return capture_destination(guard, None, acknowledged=seen), seen


@dataclass(frozen=True, slots=True)
class Offer:
    """What an admitted request carries; by default exactly the verified backup."""

    admission: Admission | None = None
    snapshot_id: str | None = None
    proof: VerifiedAccount | None = None
    changes: tuple[AccountChange, ...] = ()
    reader: Reader = fingerprints


def stage_admitted(
    site: Site,
    fx: Fixture,
    outgoing: Destination | None = None,
    offer: Offer | None = None,
) -> StagedRestore:
    """Stage the fixture's backup as an approved snapshot, by default without proof."""
    identity = snapshot_identity(fx.manifest)
    offer = Offer() if offer is None else offer
    sid = identity if offer.snapshot_id is None else offer.snapshot_id
    receipt = RestoreReceipt(sid, 100, changes=offer.changes)
    where = Destination(None, None, None) if outgoing is None else outgoing
    approved = Admission(identity) if offer.admission is None else offer.admission
    asked = RestoreRequest(offer.proof, receipt, where, offer.reader, approved)
    return stage_restore(site.owner, site.storage, fx.backup, fx.scratch, asked)
