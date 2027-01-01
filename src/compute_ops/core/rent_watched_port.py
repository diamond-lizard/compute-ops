#!/usr/bin/env python3
# Imported by a delivery's cleanup: note each delete its port is asked to send.
"""Reads pass through; only identities and send attempts are remembered."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.core.deletion_port import DeletionPort, Sent, Target
    from compute_ops.core.rent_delivery_sent import Dispatched
    from compute_ops.core.state.deletion_types import Presence
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class WatchedPort:
    """A deletion port which notes each target ID, and each delete before sending."""

    port: DeletionPort
    sent: Dispatched

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Read through the wrapped port; cleanup reads proven IDs alone."""
        self.sent.identified(target.kind, target.identity)
        return self.port.observe(target, inventory=inventory)

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Read through the wrapped port."""
        return self.port.survey(instance, label)

    def users(self, volume: Target, *, once: bool = False) -> tuple[ResourceId, ...]:
        """Read through the wrapped port."""
        return self.port.users(volume, once=once)

    def listed_label(self, instance: ResourceId) -> str | None:
        """Read through the wrapped port."""
        return self.port.listed_label(instance)

    def send(self, target: Target) -> Sent:
        """Note the delete, then send it; a failure may still have delivered it."""
        self.sent.identified(target.kind, target.identity)
        self.sent.deletes.add(target.kind)
        return self.port.send(target)
