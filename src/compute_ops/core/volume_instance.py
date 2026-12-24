#!/usr/bin/env python3
# Imported by every volume delete: keep a fresh volume while its instance may exist.
"""An instance once gone can be listed again, and its volume may then be in use."""

from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.instance_names import qualified
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.installation import installation
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.volume_owner import made_for
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.deletion_port import DeletionPort


class VolumeKeptError(StateError):
    """Raised when a volume's instance is listed or not shown to be absent."""


def kept_for(
    root: Path, port: DeletionPort, volume: Target, *, unsettled_only: bool
) -> str | None:
    """Say why nothing may be sent for this volume now, after one complete listing.

    Only a rental's fresh volume whose instance was let go of is read for; with
    ``unsettled_only``, only while that rental's cleanup is unsettled.
    """
    if volume.kind is not ResourceKind.VOLUME:
        return None
    with installation(root) as tree, snapshot(tree) as db:
        found = made_for(db, volume.identity)
    if found is None or (unsettled_only and not found.unsettled):
        return None
    instance, name = None, f"the instance labelled {found.label}"
    if found.instance is not None:
        instance = Target(found.instance, ResourceKind.INSTANCE)
        name = f"instance {qualified(found.instance)} (label {found.label})"
    seen = port.survey(instance, found.label)
    if seen is Presence.ABSENT:
        return None
    if seen is Presence.LIVE:
        return (
            f"{name}, which it was made for, or an instance with that label is "
            "listed, so the volume may be in use and is kept"
        )
    return (
        f"no complete instance listing shows {name}, which it was made for, to be "
        "absent, so the volume is kept"
    )


def require_free(
    root: Path, port: DeletionPort, volume: Target, *, unsettled_only: bool
) -> None:
    """Refuse before anything is sent or recorded; see ``kept_for``."""
    if why := kept_for(root, port, volume, unsettled_only=unsettled_only):
        message = f"volume {volume.qualified} was not deleted, nothing was sent: {why}"
        raise VolumeKeptError(message)
