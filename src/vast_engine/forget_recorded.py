#!/usr/bin/env python3
# Read what the local state records about one resource, for a forget prompt.
"""A guarded snapshot of one exact provider, kind and number; nothing is written."""

from typing import TYPE_CHECKING

from vast_engine.forgetting import NothingRecordedError
from vast_engine.identity import ResourceKind
from vast_engine.native_ids import native_number
from vast_engine.state.bindings import verify_account
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.removal import pending_disposal
from vast_engine.state.resources import recorded

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.identity import ResourceId
    from vast_engine.state.bindings import VerifiedAccount

STRANDED = "host-key record (its removal was interrupted)"


def has_record(root: Path, identity: ResourceId, kind: ResourceKind) -> bool:
    """Return whether a resource record remains under this exact key."""
    with installation(root) as tree, snapshot(tree) as db:
        return recorded(db, identity, kind) is not None


def recorded_lines(
    root: Path,
    proof: VerifiedAccount,
    identity: ResourceId,
    kind: ResourceKind,
) -> list[str]:
    """Return one line per local record the identity leaves behind.

    An instance whose record is gone but whose pin slot is still being removed,
    after an interruption, leaves just that slot. Raises when nothing at all is
    recorded under this exact kind and number.
    """
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        item = recorded(db, identity, kind)
        stranded = (
            kind is ResourceKind.INSTANCE and pending_disposal(db, identity) is not None
        )
    if item is None:
        if stranded:
            return [STRANDED]
        raise NothingRecordedError(native_number(identity.native_id))
    lines = [f"{kind.value} record '{item.target.label}'"]
    if kind is ResourceKind.INSTANCE and item.slot is not None:
        lines.append("host-key record")
    return lines
