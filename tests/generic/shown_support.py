#!/usr/bin/env python3
# Describe a target to destroy from a real read of a disposable root's state.
"""A preview as the engine builds one, apart from the provider-derived detail."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.destroy_preview import UNCLAIMED, DestructionPreview
from compute_ops.core.preview_local import read_recorded
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.state_access import StateAccess


class Placed(Protocol):
    """Anything that carries the access of a disposable root."""

    @property
    def access(self) -> StateAccess:
        """Return the caller's access to the root."""
        ...


def shown(
    place: Placed,
    kind: ResourceKind = ResourceKind.INSTANCE,
    vast_id: int | str = 9,
    work: tuple[str, ...] = (),
) -> DestructionPreview:
    """Describe a target as a preview does: from a real read of the site's state."""
    seen = read_recorded(place.access, kind, str(vast_id))
    return DestructionPreview(
        what=f"{kind.value} {vast_id}",
        label=UNCLAIMED if seen.label is None else seen.label,
        detail="it exists",
        work_in_progress=work,
        read=seen,
    )
