#!/usr/bin/env python3
# Read what local state says about adopting one target, in one short snapshot.
"""No writer or provider call is held; the stamp and recovery come from one read."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.adoption_lookup import Candidate, classify
from compute_ops.core.state.adoption_past import kept_volumes
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.resources import Target
    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class Local:
    """The revision read, the pending recovery's stamp and the path that applies."""

    stamp: Stamp
    recovery: Stamp | None
    candidate: Candidate


def read_local(
    root: Path, proof: VerifiedAccount, target: Target, prefix: str
) -> Local:
    """Classify the target under the verified account, refusing any conflict."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        found = classify(db, target, prefix)
        recovery = pending_recovery(db)
        current = None if recovery is None else recovery.current
        return Local(stamp(db), current, found)


def read_volumes(root: Path, target: Target) -> tuple[ResourceId, ...]:
    """Name the volumes kept with this instance, as the state has them now."""
    with installation(root) as tree, snapshot(tree) as db:
        return kept_volumes(db, target)
