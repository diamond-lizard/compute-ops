#!/usr/bin/env python3
# Change an outgoing installation through its own transaction rules.
"""A real owner transaction under the writer; never a raw edit of the database."""

from typing import TYPE_CHECKING
from uuid import uuid4

from attempt_support import POLICY
from state_support import ACCOUNT

from compute_ops.core.state.connections import connection
from compute_ops.core.state.creation_result import adopt_manual
from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import inspect_pins
from compute_ops.core.state.recovery_progress import Action, Resolution, repair
from compute_ops.core.state.resources import Observation, Target
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

AT = 7


def adopt_in_recovery(tmp_path: Path, native_id: str = "vol-9") -> None:
    """Record one manual adoption as a real resolution of the active recovery."""
    root = tmp_path / "state"
    label = f"{POLICY.prefix}_{uuid4().hex}"
    target = Target(ResourceId(ACCOUNT.provider, native_id), ResourceKind.VOLUME, label)
    action = Resolution(
        action=Action.ADOPT, kind=ResourceKind.VOLUME, native_id=native_id, at=AT
    )
    with writer(root) as owner:
        expected = local_evidence(owner.root).observed
        seen = Observation(target, AT, inspect_pins(root / "active"))
        with (
            installation(root, owner) as tree,
            connection(tree.path, tree) as db,
            repair(db, expected, ACCOUNT, action),
        ):
            adopt_manual(db, ACCOUNT, seen, POLICY.prefix)
