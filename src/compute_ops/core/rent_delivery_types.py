#!/usr/bin/env python3
# Name what delivering one accepted rental exchanges with its provider and caller.
"""Provider-neutral ports and the typed result of a delivery."""

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from compute_ops.core.failed_startup import Blacklisting
from compute_ops.core.stderr_line import warn_on_stderr
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.destroy_resume_results import Resolved
    from compute_ops.core.failed_startup import FailedStartup
    from compute_ops.core.original_observation import AttemptLookup
    from compute_ops.core.readiness_deadlines import ReadinessPorts
    from compute_ops.core.rent_orders import InstanceOrder, Sender, VolumeOrder
    from compute_ops.core.rental_cleanup_report import CleanupResult
    from compute_ops.core.rental_resource_report import ResourceReport
    from compute_ops.core.rental_sighting import Locate
    from compute_ops.core.reported_terms import Report
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.resources import Resource
    from compute_ops.core.terms_comparison import TermsComparison
    from compute_ops.core.waiting import Waiting
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class DeliveryPorts:
    """Typed provider callables; ``session`` returns None to leave cleanup undone.

    The one rate wait is ``waiting.interval_seconds`` slept on ``waiting.sleep``.
    ``readiness`` is per instance; ``reader`` serves pin repair; ``target`` is timed
    and reports every read that returns the instance. Both pass on the terms each
    read reports; ``warn`` shows a difference from the accepted ones at once;
    ``notice`` names a created, billing instance, terminal or not.
    """

    send_volume: Sender[VolumeOrder]
    send_instance: Sender[InstanceOrder]
    lookup: AttemptLookup
    waiting: Waiting
    readiness: Callable[[Resource, Report], ReadinessPorts]
    reader: Reader
    target: Locate
    session: Callable[[VerifiedAccount], Resolved | None]
    warn: Callable[[str], None] = warn_on_stderr
    notice: Callable[[str], None] = warn_on_stderr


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
    """The settled result; ``cleanup`` carries any retry ticket it earned.

    A READY result may lack ``readiness``: its record could not be read after
    readiness was proven. ``instance`` then still names the rental.
    ``blacklist_note`` words what ``blacklisting`` did, or how to add the machine.
    """

    status: Status
    detail: str
    instance: Resource | None = None
    volume: Resource | None = None
    readiness: Readiness | None = None
    unresolved: Unresolved | None = None
    failure: ProviderFailure | None = None
    cleanup: CleanupResult | None = None
    resources: tuple[ResourceReport, ...] = ()
    compared: TermsComparison | None = None  # set once an instance was created
    startup: FailedStartup | None = None  # a startup which lists the machine
    blacklisting: Blacklisting = Blacklisting.NOT_APPLICABLE
    blacklist_note: str = ""

    def terms_lines(self) -> list[str]:
        """Word the accepted-terms comparison, offering destroy unless it is gone."""
        if self.compared is None:
            return []
        there = self.status is Status.READY or any(
            r.kind is ResourceKind.INSTANCE for r in self.resources
        )
        return self.compared.lines(destroyable=there)
