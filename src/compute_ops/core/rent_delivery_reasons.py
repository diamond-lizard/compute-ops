#!/usr/bin/env python3
# Word why a delivery could not finish, from typed evidence and noted facts.
"""Provider text is quoted only where an ``SshError`` carries it in its cause."""

import sqlite3
from typing import TYPE_CHECKING, Final

from compute_ops.core.candidate_evidence import detail
from compute_ops.core.instance_names import qualified
from compute_ops.core.mount_check import VolumeNotMountedError
from compute_ops.core.mount_pin import MOUNT_TIMEOUTS, timeout_cause
from compute_ops.core.readiness_terms import AttachmentRejectedError
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.ssh_errors import SshError
from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.core.volume_shared import VolumeSharedError
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.rental_selection_types import PreparedRental
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.identity import ResourceKind

# Failures of the instance or the provider, worded as the instance not being ready.
_UNREADY: Final = (
    SshError,
    AttachmentRejectedError,
    *MOUNT_TIMEOUTS,
    VolumeNotMountedError,
    UnverifiedPinError,
)


def reason(error: Exception) -> str:
    """Describe a failure by kind and cause.

    Local state and system errors keep their own text. An ``SshError`` adds its
    cause, which may quote ssh or the provider: what is quoted is escaped, and a
    provider message or ssh text is also cut short. A mount stage which timed out
    adds its own text, escaped, and the cause of an ``SshError`` it rose from.
    Anything else is named by its class alone, as its text could hold anything.
    """
    if isinstance(error, (SelectionError, VolumeSharedError)):  # both own their text
        return str(error)
    if isinstance(error, ProviderCallError):
        return f"provider call failed ({error.failure.cause.value})"
    name = type(error).__name__
    if isinstance(error, _UNREADY):
        cause = error.cause if isinstance(error, SshError) else ""
        if isinstance(error, MOUNT_TIMEOUTS):
            cause = timeout_cause(error)
        return f"{name}: the instance did not become ready{cause}"
    if isinstance(error, (StateError, OSError)):
        return str(error)
    if isinstance(error, sqlite3.Error):
        return f"State database operation failed: {error}"
    return f"unexpected error in the program ({name})"


def unresolved_reason(
    provider: str, outcome: Unresolved, kind: ResourceKind, saved: str | None = None
) -> str:
    """Say what stays unknown after a create, and what the wait had to report.

    ``saved`` is the unproven ID the attempt keeps, which only a listing can prove.
    """
    named = detail(outcome.observation, provider)
    why = f"the {kind.value} create is unresolved{named}"
    if saved is not None:
        why = f"{why}; its saved unproven ID is {kind.value} {provider}:{saved}"
    if outcome.offer_gone:
        gone = f"{provider.capitalize()} reports the offer gone"
        why = f"{why}; {gone}, but a created {kind.value} has not been ruled out"
    return why


def interrupted_reason(error: BaseException) -> str:
    """Keep what the interrupted step noted, such as a create it could not save."""
    notes = getattr(error, "__notes__", ())
    return "; ".join(["interrupted by the operator", *notes])


def recorded_notice(instance: Resource, plan: PreparedRental) -> str:
    """Say which offer was accepted, then name its billing, starting instance."""
    return (
        f"Offer {qualified(plan.request.instance)} accepted.\n"
        f"Instance {qualified(instance.target.identity)} created. It now bills. "
        f"Startup may take up to {plan.policy.readiness_timeout_s} seconds."
    )
