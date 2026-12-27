#!/usr/bin/env python3
# Share the first quote, error classes, reports and wording of a delivery.
"""Nothing here sends to a provider; it only reads state and describes it."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import destroy_command
from compute_ops.core.mount_check import VolumeNotMountedError
from compute_ops.core.readiness_terms import (
    AttachmentNotVerifiedError,
    AttachmentRejectedError,
)
from compute_ops.core.rent_delivery_types import Delivery
from compute_ops.core.rental_cleanup_lookup import read_work
from compute_ops.core.rental_resource_report import Holding, resources
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.ssh_errors import SshError, cause_of
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rent_delivery_types import Status
    from compute_ops.core.rent_dispatch import Flow
    from compute_ops.core.rental_resource_report import ResourceReport
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.readiness import Readiness
    from compute_ops.core.state.terms import Quote
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount

CLASSIFIED: Final = (
    SelectionError,
    ProviderCallError,
    SshError,
    AttachmentRejectedError,
    AttachmentNotVerifiedError,
    VolumeNotMountedError,
    UnverifiedPinError,
)


def first_quote(plan: PreparedRental) -> Quote:
    """Return the accepted terms of the first create; a fresh volume comes first."""
    choice = plan.volume
    if choice is not None and choice.attach is None and choice.terms is not None:
        return choice.terms
    return plan.terms


def who(proof: VerifiedAccount) -> tuple[str, str]:
    """Return the provider and account a proof speaks for."""
    return proof.provider, proof.account_id


def reason(error: Exception) -> str:
    """Describe a classified failure by kind and cause; no provider text."""
    if isinstance(error, SelectionError):
        return str(error)
    if isinstance(error, ProviderCallError):
        return f"provider call failed ({error.failure.cause.value})"
    return f"{type(error).__name__}: the instance did not become ready{cause_of(error)}"


def level(facts: Readiness) -> str:
    """Say which mount evidence level was durably achieved."""
    return f"mount evidence: {facts.achieved.value if facts.achieved else 'none'}"


def detail(why: str, reports: tuple[ResourceReport, ...], command: str) -> str:
    """Name the failure, what each resource still is, and how to delete it."""
    todo = [
        f"to delete: {destroy_command(Target(found, r.kind), command)}"
        for r in reports
        if r.holding is Holding.SURVIVING and (found := r.identity) is not None
    ]
    return "; ".join([why, *(r.detail for r in reports), *todo])


def hold(
    flow: Flow,
    status: Status,
    why: str,
    *,
    unresolved: Unresolved | None = None,
    failure: ProviderFailure | None = None,
) -> Delivery:
    """Report what the rental still holds; nothing is looked up or deleted."""
    reports = resources(read_work(flow.run))
    text = detail(why, reports, flow.access.tool.command_name)
    return Delivery(
        status,
        text,
        volume=flow.volume,
        unresolved=unresolved,
        failure=failure,
        resources=reports,
    )
