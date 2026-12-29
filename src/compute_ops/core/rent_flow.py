#!/usr/bin/env python3
# Hold what the steps of one delivery share.
"""A plain mutable record; it reads, sends and decides nothing."""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from compute_ops.core.failed_startup import failed_startup
from compute_ops.core.interrupt_hold import HeldInterrupt
from compute_ops.core.rent_delivery_sent import Dispatched

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import RateWindow, Refused, Unresolved
    from compute_ops.core.failed_startup import FailedStartup
    from compute_ops.core.rent_delivery_types import DeliveryPorts
    from compute_ops.core.rental_run import RentalRun
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.startup_stage import Unstarted
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.state.terms import Quote
    from compute_ops.core.state_access import StateAccess

type Ended = Exception | Unresolved | Refused | RateWindow


@dataclass(slots=True)
class Flow:
    """One delivery in progress: run, ports, accepted plan and the latest check."""

    run: RentalRun
    access: StateAccess
    selection: SelectionPorts
    ports: DeliveryPorts
    plan: PreparedRental
    first: Quote
    current: PreparedRental
    volume: Resource | None = None
    declined: str = ""
    cleaning: bool = False
    sent: Dispatched = field(default_factory=Dispatched)
    instance: Resource | None = None
    facts: Readiness | None = None  # readiness, once durable evidence proves it
    proven: bool = False  # cleanup found the rental already ready
    startup: FailedStartup | None = None
    original: Unresolved | None = None  # a create wait which earned cleanup
    ending: Ended | None = None  # what ended the startup, before it is worded
    ctrl_c: HeldInterrupt = field(default_factory=HeldInterrupt)

    def unstarted(self, error: Unstarted) -> None:
        """Keep what the blacklist needs of a failed startup."""
        limit = self.plan.policy.readiness_timeout_s
        self.startup = failed_startup(error, limit)
