#!/usr/bin/env python3
# Read what the local state records about one resource, for a forget prompt.
"""A guarded snapshot of one exact provider, kind and ID; nothing is written."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CHANGED
from compute_ops.core.forgetting import NothingRecordedError
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.removal import pending_disposal
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.transactions import stamp
from compute_ops.core.state.unseen_instances import unseen_instance
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.verified_account import key_warning

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp
    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount

STRANDED = "host-key record (its removal was interrupted)"


def has_record(root: Path, identity: ResourceId, kind: ResourceKind) -> bool:
    """Return whether a resource record remains under this exact key."""
    with installation(root) as tree, snapshot(tree) as db:
        return recorded(db, identity, kind) is not None


@dataclass(frozen=True, slots=True)
class Shown:
    """The record lines a forget prompt lists and the stamp they were read at.

    ``unseen`` is set for an instance no read has shown; ``warning`` is the key's.
    """

    observed: Stamp
    lines: list[str]
    warning: str
    unseen: UnseenInstance | None = None


def recorded_lines(
    root: Path, proof: VerifiedAccount, identity: ResourceId, kind: ResourceKind
) -> Shown:
    """Return one line per local record the identity leaves behind, with its stamp.

    An instance whose record is gone but whose pin slot is still being removed,
    after an interruption, leaves just that slot. Raises when nothing at all is
    recorded under this exact kind and ID.
    """
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
        item = recorded(db, identity, kind)
        stranded = (
            kind is ResourceKind.INSTANCE and pending_disposal(db, identity) is not None
        )
        observed = stamp(db)
        unseen = unseen_instance(db, identity, kind)
    warning = key_warning(kind, sees_every_instance=proof.sees_every_instance)
    if item is None:
        if stranded:
            return Shown(observed, [STRANDED], warning)
        raise NothingRecordedError(identity.native_id)
    lines = [f"{kind.value} record '{item.target.label}'"]
    if kind is ResourceKind.INSTANCE and item.slot is not None:
        lines.append("host-key record")
    return Shown(observed, lines, warning, unseen)


def require_shown(
    root: Path,
    proof: VerifiedAccount,
    target: tuple[ResourceId, ResourceKind],
    shown: Shown,
) -> None:
    """Refuse unless what the prompt listed still stands, as read afresh.

    A different installation voids the answer even at an equal revision; at
    another revision of the same one the lines are derived again and compared.
    """
    now = recorded_lines(root, proof, *target)
    if now.observed.installation_id != shown.observed.installation_id:
        raise StateError(CHANGED)
    if now.observed != shown.observed and (now.lines, now.unseen) != (
        shown.lines,
        shown.unseen,
    ):
        raise StateError(CHANGED)
