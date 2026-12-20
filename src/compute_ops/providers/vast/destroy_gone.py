#!/usr/bin/env python3
# Decide what a destruction does when the account no longer lists its target.
"""A vanished target is only ever closed out, and only if that is what was shown."""

from typing import TYPE_CHECKING

from compute_ops.core.destroy_binding import CHANGED
from compute_ops.core.destruction import VolumeAbsentError
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_states import absent_for_destroy

if TYPE_CHECKING:
    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.state.deletion_types import TargetCheck


def absent(
    kind: ResourceKind, vast_id: int, command_name: str, *, closed: bool = False
) -> Exception:
    """Name what is missing, in the words the preview used for it."""
    if kind is ResourceKind.VOLUME:
        return VolumeAbsentError(vast_id, command_name, closed=closed)
    return absent_for_destroy(vast_id, command_name, closed=closed)


def is_gone(
    target: tuple[ResourceKind, int],
    preview: DestructionPreview,
    check: TargetCheck,
    command_name: str,
) -> bool:
    """Return whether the target is gone, as the preview said it was.

    A target that vanished after it was shown as listed is refused, with the
    plain absence message. One shown as gone that is listed again is refused
    as a change: nothing shown was agreed to for destroying it.
    """
    gone = check.presence is not Presence.LIVE
    if gone != preview.absent:
        raise absent(*target, command_name) if gone else StateError(CHANGED)
    return gone
