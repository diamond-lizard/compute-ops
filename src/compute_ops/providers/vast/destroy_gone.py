#!/usr/bin/env python3
# Name what is missing in the words the preview and the operator already know.
"""A vanished target is only ever closed out, and only if that is what was shown."""

from compute_ops.core.destruction import VolumeAbsentError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.instance_states import absent_for_destroy


def absent(
    kind: ResourceKind, vast_id: int, command_name: str, *, closed: bool = False
) -> Exception:
    """Name what is missing, in the words the preview used for it."""
    if kind is ResourceKind.VOLUME:
        return VolumeAbsentError(vast_id, command_name, closed=closed)
    return absent_for_destroy(vast_id, command_name, closed=closed)
