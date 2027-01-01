#!/usr/bin/env python3
# Probe the writer lock from inside the scripted provider, guest and state clock.
"""Every recorded stage was reached while a second writer was refused."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

import pytest
from destroy_resume_support import KindPort
from rent_delivery_support import Site, plan_of
from rental_selection_market_support import selection_ports

from compute_ops.core.rent_delivery import deliver
from compute_ops.core.state.locks import WriterBusyError, writer

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.deletion_port import Sent, Target
    from compute_ops.core.rent_delivery_types import Delivery, DeliveryPorts


@dataclass
class Probes:
    """Every stage reached, each recorded only after a second writer was refused."""

    site: Site
    events: list[str] = field(default_factory=list)
    written: list[int] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Probe in every ssh and ssh-keygen command and in the identity check."""
        fake = self.site.world.fake
        fake.during = lambda: self.held(fake.commands[-1][0])
        self.site.world.on_identity = lambda: self.held("mount")

    def held(self, stage: str) -> None:
        """Require the lock to refuse a second writer, then note the stage."""
        with pytest.raises(WriterBusyError), writer(self.site.access.root):
            pass
        self.events.append(stage)

    def clock(self) -> int:
        """Read the state clock, which every state write asks before writing."""
        self.held("write")
        self.written.append(self.site.access.clock())
        return self.written[-1]

    def deliver(self, ports: DeliveryPorts) -> Delivery:
        """Deliver the accepted plan under the caller's writer."""
        site, plan = self.site, plan_of(self.site)
        access = replace(site.access, clock=self.clock)
        with writer(site.access.root) as owner:
            sel = selection_ports(site.market, site)
            return deliver(owner, access, plan, sel, ports, None)


@dataclass(slots=True)
class ProbedPort(KindPort):
    """A scripted deletion port which probes the lock before each send."""

    during: Callable[[], None] = field(default_factory=lambda: lambda: None)

    def send(self, target: Target) -> Sent:
        """Probe, then answer as scripted."""
        self.during()
        return KindPort.send(self, target)
