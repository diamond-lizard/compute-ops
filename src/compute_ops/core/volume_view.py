#!/usr/bin/env python3
# Describe a recorded volume together with where vast.ai says it now sits.
"""Placement is a live fact from the provider listing, never a stored one."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_number

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class ExistingVolume:
    """A recorded volume that vast.ai confirms it still holds, and where."""

    identity: ResourceId
    machine_id: int

    @property
    def volume_id(self) -> int:
        """Return the provider's whole number for the volume, round-tripped."""
        return native_number(self.identity.native_id)
