#!/usr/bin/env python3
# Read provider lookups strictly: one exact, uniquely labelled live target.
"""Foreign, absent, duplicate, contradictory and inconclusive evidence all refuse."""

from typing import TYPE_CHECKING, Final

from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
    Unlabelled,
)

if TYPE_CHECKING:
    from compute_ops.core.adoption_types import AdoptRequest
    from compute_ops.core.state.resources import Target
    from compute_ops.providers.base.provider_observation import LookupResult

_REASONS: Final = {
    Inconclusive.LABELS_UNAVAILABLE: "the listing reports resources without names",
    Inconclusive.AMBIGUOUS_MATCH: "several resources carry that label",
    Inconclusive.INCOMPLETE_INVENTORY: "the listing is incomplete",
    Inconclusive.FAILED_READ: "the provider could not be read",
}


def _why(found: Inconclusive | Unlabelled, provider: str) -> str:
    """Say what kept the listing undecided, naming any unlabelled instances."""
    if isinstance(found, Unlabelled):
        return found.describe(provider)
    return _REASONS[found]


def read_target(found: LookupResult[Target], request: AdoptRequest) -> Target:
    """Return the exact named target the provider showed, with its label."""
    what = f"{request.kind.value} {request.qualified}"
    if isinstance(found, ExactMatch):
        target = found.value
        if (target.identity, target.kind) != (request.identity, request.kind):
            message = f"The provider returned another resource than {what}"
            raise StateError(message)
        return target
    if isinstance(found, CompleteNegative):
        message = f"{what} is not on the account, so there is nothing to adopt"
        raise StateError(message)
    message = f"Cannot verify {what}: {_why(found, request.identity.provider)}"
    raise StateError(message)


def require_unique(target: Target, listing: LookupResult[Target]) -> None:
    """Require a complete listing in which only this target carries its label."""
    if isinstance(listing, ExactMatch):
        if listing.value == target:
            return
        message = f"Another {target.kind.value} carries the label {target.label}"
    elif isinstance(listing, CompleteNegative):
        message = f"The complete listing does not show {target.label}: contradictory"
    else:
        why = _why(listing, target.identity.provider)
        message = f"Cannot rule out duplicates of {target.label}: {why}"
    raise StateError(message)
