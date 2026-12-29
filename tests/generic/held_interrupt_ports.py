#!/usr/bin/env python3
# Imported by the held Ctrl-C tests: a market and a port which note their steps.
"""Each step may press Ctrl-C; all else answers as the scripted fakes do."""

from typing import TYPE_CHECKING

from destroy_resume_support import KindPort
from rental_selection_market_support import Market

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from collections.abc import Sized

    from held_interrupt_support import Steps

    from compute_ops.core.deletion_port import Target
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


class Checked(Market):
    """Note each account check made once an instance create has been sent."""

    steps: Steps
    orders: Sized = ()

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Reach the step, then answer as the market does."""
        if self.orders:
            self.steps.reached("account check")
        return Market.check_access(self)


class Pressing(KindPort):
    """Note each delete before it is sent."""

    steps: Steps

    def send(self, target: Target) -> Sent:
        """Reach the step, then answer as scripted."""
        self.steps.reached(f"delete {target.kind.value}")
        return KindPort.send(self, target)


def pressing(steps: Steps) -> Pressing:
    """Return a port which acknowledges both deletes."""
    port = Pressing([Presence.LIVE], [Sent(Reply.DELETED)] * 2)
    port.steps = steps
    return port
