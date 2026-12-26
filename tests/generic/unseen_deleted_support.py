#!/usr/bin/env python3
# Leave a never shown instance with an acknowledged delete which stays pending.
"""The unreadable or unscripted listing is what keeps each one unsettled."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Protocol

import pytest
from acknowledged_support import ABSENT, ACK, UNKNOWN
from destroy_records import instance
from destroy_resume_support import KindPort
from destroy_support import site
from port_support import at
from rent_delivery_support import plan_of, ports_of
from rent_lifecycle_support import Fresh
from shown_support import shown
from test_rent_delivery import go
from test_unseen_cleanup import Hidden, never_ready

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.rental_selection_types import RentalSelection

NEVER = "The provider never showed instance vast:"


class Record(Protocol):
    """A record maker of ``destroy_records`` which can leave instance 9 unseen."""

    def __call__(self, place: Site, *, unseen: bool = False) -> object:
        """Record the instance."""


@dataclass
class Blind(Hidden):
    """Unlisted until a delete is sent; then its listings answer ``after``."""

    after: Presence = Presence.UNKNOWN

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Answer an instance listing read after a send from ``after``."""
        seen = super().observe(target, inventory=inventory)
        instance_listing = inventory and target.kind is ResourceKind.INSTANCE
        return self.after if instance_listing and self.sends else seen


def failed(parent: Path, port: Hidden, named: RentalSelection | None = None) -> Fresh:
    """Fail a rental whose instance is never shown before it gives up."""
    place = Fresh(parent=parent, port=port)
    ports = replace(ports_of(place), target=never_ready(sighted=False))
    plan = plan_of(place) if named is None else plan_of(place, named)
    go(place, plan, ports)
    return place


def stuck(parent: Path, reply: Reply = Reply.DELETED) -> tuple[Fresh, Blind]:
    """Fail a rental on its own new volume whose instance was never shown.

    Every instance delete gets ``reply`` and no later listing can be read.
    """
    port = Blind([ABSENT], [Sent(reply)] * 9)
    return failed(parent, port), port


def unconfirmed(parent: Path, record: Record = instance) -> Site:
    """Destroy a never shown instance 9: acknowledged, but no listing was read."""
    place = site(parent)
    record(place, unseen=True)
    preview = replace(shown(place), unlisted=True)
    port = KindPort([ABSENT, ABSENT, UNKNOWN], [ACK])
    with pytest.raises(UnseenPendingError):
        destroy(port, place.access, at(), preview, place.plan())
    return place
