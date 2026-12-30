#!/usr/bin/env python3
# Judge the Vast volume proof level and whether a guest mount is that volume.
"""A live volume is told apart by the directory its mount is taken from."""

import re
from typing import TYPE_CHECKING, Final

from compute_ops.providers.base.provider_inventory import VerificationLevel, VolumeInfo
from compute_ops.providers.base.provider_mount_identity import IdentityResult

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_inventory import GuestMount
    from compute_ops.providers.base.provider_quotes import VolumeQuote

_VOLUME_DIRECTORY: Final = re.compile(r"V\.([1-9][0-9]*)")


def volume_level(evidence: VolumeInfo | VolumeQuote) -> VerificationLevel:
    """Prove identity for a live volume, and nothing for capacity not yet made."""
    if isinstance(evidence, VolumeInfo):
        return VerificationLevel.EXACT_IDENTITY
    return VerificationLevel.UNSUPPORTED


def mount_identity(volume: ResourceId, mount: GuestMount) -> IdentityResult:
    """Compare the mount's root, ``.../volumes/V.<id>/_data``, with the volume.

    Another number there is a mismatch; any other spelling proves nothing, and
    so does a replaced byte.
    """
    parts = mount.root.split("/")
    if not mount.root.startswith("/") or "\ufffd" in f"{mount.root}{mount.path}":
        return IdentityResult.INCONCLUSIVE
    if len(parts) < len(("", "volumes", "name", "_data")):
        return IdentityResult.INCONCLUSIVE
    named = _VOLUME_DIRECTORY.fullmatch(parts[-2])
    if named is None or (parts[-3], parts[-1]) != ("volumes", "_data"):
        return IdentityResult.INCONCLUSIVE
    same = named[1] == volume.native_id
    return IdentityResult.MATCH if same else IdentityResult.MISMATCH
