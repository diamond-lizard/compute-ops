#!/usr/bin/env python3
# Name what delivering one rental hands each provider create.
"""Provider-neutral orders and the sender that takes one."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unidentified
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.providers.base.identity import ResourceId


@dataclass(frozen=True, slots=True)
class VolumeOrder:
    """What the volume sender needs: the durable attempt and the accepted plan."""

    attempt: Attempt
    plan: PreparedRental


@dataclass(frozen=True, slots=True)
class InstanceOrder:
    """Durable attempt, exact current plan, image and the attached volume read back."""

    attempt: Attempt
    plan: PreparedRental
    image: str
    volume: ResourceId | None


class Sender[Order](Protocol):
    """Send one create; a provider failure raises ProviderCallError."""

    def __call__(self, order: Order, /) -> ResourceId | Unidentified:
        """Return the exact created ID, or say the reply carried none."""
