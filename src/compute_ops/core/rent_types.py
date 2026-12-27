#!/usr/bin/env python3
# Name the ports, askers, stages and typed results of one internal rent.
"""Plain values only; nothing here asks, spends or reads a provider."""

import time
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from typing import TYPE_CHECKING

from compute_ops.core.state.values import checked_integer

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.destroy_resume_results import Resolver
    from compute_ops.core.rent_delivery_types import Delivery, DeliveryPorts
    from compute_ops.core.rental_charge_observe import Reader
    from compute_ops.core.rental_recovery_ports import Ports as RecoveryPorts
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import RentalSelection
    from compute_ops.core.reports.inventory_types import InstanceListing
    from compute_ops.core.retry_quit_choice import Outcome, Terminal
    from compute_ops.core.settlement_session import Resolver as SessionResolver
    from compute_ops.core.waiting import Waiting


class Status(StrEnum):
    """How one rent ended; only ``RENTED`` means an instance is ready."""

    RENTED = "rented"
    DECLINED = "declined"
    CHARGES = "charges"
    BLOCKED = "blocked"
    STALE = "stale"
    FOLLOW_UP = "follow_up"
    RETRY_LIMIT = "retry_limit"


@dataclass(frozen=True, slots=True)
class Askers:
    """The three separate people-facing questions; none stands for another."""

    consent: Confirmation
    charges: Terminal
    retry: Terminal


@dataclass(frozen=True, slots=True)
class Preflight:
    """Before spending: ``listing`` reads all, ``programs`` checks local tools."""

    selection: SelectionPorts
    resolve: Resolver
    recovery: RecoveryPorts
    listing: InstanceListing
    programs: Callable[[], None]
    prices: Reader | None = None
    sleep: Callable[[float], None] = time.sleep


@dataclass(frozen=True, slots=True)
class RentPorts:
    """Preflight, delivery and the sessions retry-or-quit reads; no provider import."""

    preflight: Preflight
    delivery: DeliveryPorts
    sessions: SessionResolver


@dataclass(frozen=True, slots=True)
class RentRequest:
    """What was named, how long a settlement may wait, and the retry bound."""

    selection: RentalSelection
    waiting: Waiting
    retries: int = 1

    def __post_init__(self) -> None:
        """Refuse a bool or negative retry bound and an unusable settlement wait."""
        checked_integer(self.retries)
        wait = self.waiting
        usable = isfinite(wait.timeout_seconds) and wait.timeout_seconds >= 0
        paced = isfinite(wait.interval_seconds) and wait.interval_seconds > 0
        if not (usable and paced):
            message = "The settlement wait needs a finite timeout and a positive pace"
            raise ValueError(message)


@dataclass(frozen=True, slots=True)
class RentResult:
    """A typed ending; ``detail`` never carries an endpoint or credential."""

    status: Status
    detail: str
    delivery: Delivery | None = None
    outcome: Outcome | None = None
    earlier: tuple[RentResult, ...] = ()
