#!/usr/bin/env python3
# Describe a target to destroy from a real read of a disposable root's state.
"""A preview as the engine builds one, apart from the provider-derived detail."""

from typing import TYPE_CHECKING, Protocol

from vast_engine.destroy_preview import UNCLAIMED, DestructionPreview
from vast_engine.identity import ResourceKind
from vast_engine.preview_local import read_recorded

if TYPE_CHECKING:
    from vast_engine.state_access import StateAccess


class Placed(Protocol):
    """Anything that carries the access of a disposable root."""

    @property
    def access(self) -> StateAccess:
        """Return the caller's access to the root."""
        ...


def shown(
    place: Placed,
    kind: ResourceKind = ResourceKind.INSTANCE,
    vast_id: int = 9,
    work: tuple[str, ...] = (),
) -> DestructionPreview:
    """Describe a target as a preview does: from a real read of the site's state."""
    seen = read_recorded(place.access, kind, vast_id)
    return DestructionPreview(
        what=f"{kind.value} {vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail="it exists",
        work_in_progress=work,
        read=seen,
    )
