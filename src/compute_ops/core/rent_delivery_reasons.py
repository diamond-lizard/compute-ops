#!/usr/bin/env python3
# Word why a delivery could not finish, from typed evidence and noted facts.
"""No provider text is quoted here."""

from typing import TYPE_CHECKING

from compute_ops.core.candidate_evidence import detail
from compute_ops.core.instance_names import qualified

if TYPE_CHECKING:
    from compute_ops.core.create_attempt_types import Unresolved
    from compute_ops.core.state.rental import Rental
    from compute_ops.core.state.resources import Resource
    from compute_ops.providers.base.identity import ResourceKind


def unresolved_reason(provider: str, outcome: Unresolved, kind: ResourceKind) -> str:
    """Say what stays unknown after a create, and what the wait had to report."""
    named = detail(outcome.observation, provider)
    why = f"the {kind.value} create is unresolved{named}"
    if outcome.offer_gone:
        gone = f"{provider.capitalize()} reports the offer gone"
        why = f"{why}; {gone}, but a created instance has not been ruled out"
    return why


def interrupted_reason(error: BaseException) -> str:
    """Keep what the interrupted step noted, such as a create it could not save."""
    notes = getattr(error, "__notes__", ())
    return "; ".join(["interrupted by the operator", *notes])


def recorded_notice(instance: Resource, policy: Rental) -> str:
    """Name a just-recorded instance, which bills while it is still starting."""
    return (
        f"Instance {qualified(instance.target.identity)} is created and recorded; "
        f"it now bills. Startup may take up to {policy.readiness_timeout_s} seconds."
    )
