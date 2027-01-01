#!/usr/bin/env python3
# Imported by the shared-volume tests: a port listing users, and a later rent.
"""Real state; only the port's answers and the listed users are scripted."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from rent_preview_support import REQUEST
from returned_listing_support import showing
from returned_scene_support import scene_for
from returned_volume_support import Surveyed, recovering
from state_fixtures import viewed

from compute_ops.core.deletion_port import Sent
from compute_ops.core.rent_preview import prepare
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.rent_preview import Preview
    from compute_ops.core.rent_types import RentResult

_STATE = (
    "SELECT r.cleanup_policy, r.volume_cleanup, o.stage, o.disposition "
    "FROM rental r JOIN operation o USING (op_id)"
)


@dataclass(slots=True)
class Using(Surveyed):
    """List the named instances as users of every volume, with these labels.

    An instance without a label here is one whose label cannot be read.
    """

    listed: list[str] = field(default_factory=list)
    labels: dict[str, str] = field(default_factory=dict)

    def listed_label(self, instance: ResourceId) -> str | None:
        """Answer the scripted label."""
        return self.labels.get(instance.native_id)

    def users(
        self,
        volume: Target,  # noqa: ARG002
        *,
        once: bool = False,  # noqa: ARG002
    ) -> tuple[ResourceId, ...]:
        """Answer the scripted users."""
        return tuple(ResourceId("vast", native) for native in self.listed)


def port_listing(*listed: str) -> Using:
    """Return a port which acknowledges one delete and lists these users."""
    return Using([Presence.LIVE], [Sent(Reply.DELETED)], listed=list(listed))


def rented(site: Site, port: Using) -> Preview | RentResult:
    """Prepare a later rent, which first cleans up what earlier ones left."""
    scene = scene_for(site, showing())
    with writer(scene.access.root) as owner:
        return prepare(owner, scene.access, REQUEST, recovering(scene, port))


def state_of(site: Site) -> tuple[object, ...]:
    """Return the failed rental's cleanup columns."""
    with viewed(site.bound.root) as db:
        (row,) = db.execute(_STATE).fetchall()
    return tuple(row)
