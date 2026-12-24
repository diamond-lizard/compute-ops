#!/usr/bin/env python3
# Name what delivering one accepted rental exchanges with its provider and caller.
"""Provider-neutral ports, orders and the typed result of a delivery."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.create_attempt_types import Unidentified, Unresolved
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.original_observation import AttemptLookup
    from compute_ops.core.readiness_deadlines import ReadinessPorts
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_resource_report import ResourceReport
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.rental_sighting import Locate
    from compute_ops.core.state.attempts import Attempt
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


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


@dataclass(frozen=True, slots=True)
class DeliveryPorts:
    """Typed provider callables; ``session`` returns None to leave cleanup undone.

    The one rate wait is ``waiting.interval_seconds`` slept on ``waiting.sleep``.
    ``readiness`` is per instance; ``reader`` serves pin repair; ``target`` is timed
    and reports every read that returns the instance.
    """

    send_volume: Sender[VolumeOrder]
    send_instance: Sender[InstanceOrder]
    lookup: AttemptLookup
    waiting: Waiting
    readiness: Callable[[Resource], ReadinessPorts]
    reader: Reader
    target: Locate
    session: Callable[[VerifiedAccount], Resolved | None]


class Status(StrEnum):
    """How a delivery ended; only READY means a usable, durably ready rental."""

    READY = "ready"
    UNRESOLVED_VOLUME = "unresolved_volume"
    UNRESOLVED_INSTANCE = "unresolved_instance"
    REFUSED = "refused"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


@dataclass(frozen=True, slots=True)
class Delivery:
    """The settled result; ``cleanup`` carries any retry ticket it earned."""

    status: Status
    detail: str
    instance: Resource | None = None
    volume: Resource | None = None
    readiness: Readiness | None = None
    unresolved: Unresolved | None = None
    failure: ProviderFailure | None = None
    cleanup: CleanupResult | None = None
    resources: tuple[ResourceReport, ...] = ()
