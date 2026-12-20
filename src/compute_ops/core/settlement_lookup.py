#!/usr/bin/env python3
# Turn a provider's label observation into a refusal or a verified negative.
"""Only a complete negative supports a release; no other outcome ever does."""

from typing import TYPE_CHECKING, Final, Protocol, assert_never

from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)

if TYPE_CHECKING:
    from compute_ops.providers.base.identity import ResourceId, ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult

type Observed = LookupResult[ResourceId]

_REASONS: Final = {
    Inconclusive.LABELS_UNAVAILABLE: "the listing reports resources without names",
    Inconclusive.AMBIGUOUS_MATCH: "several resources carry that label",
    Inconclusive.INCOMPLETE_INVENTORY: "the listing is incomplete or hides names",
    Inconclusive.FAILED_READ: "the provider could not be read",
}


class Lookup(Protocol):
    """A read-only label lookup for one account, built by the provider's owner."""

    @property
    def provider(self) -> str:
        """Name the provider whose labels this lookup reads."""
        ...

    def observe(self, kind: ResourceKind, label: str) -> Observed:
        """Look one exact label up; never create, delete or retry anything."""
        ...


class LiveMatchError(Exception):
    """Raised when the provider lists a resource carrying the attempt's label."""

    def __init__(
        self, found: ResourceId, kind: ResourceKind, label: str, step: str
    ) -> None:
        """Name the returned resource without claiming more than was observed."""
        super().__init__(
            f"{kind.value} {found.provider}:{found.native_id} was returned with "
            f"exactly the label {label} and may have been created by this attempt. "
            f"Nothing was released or destroyed; {step}"
        )


class UnverifiedAbsenceError(Exception):
    """Raised when a lookup cannot prove that no resource carries the label."""

    def __init__(
        self, provider: str, kind: ResourceKind, label: str, why: Inconclusive
    ) -> None:
        """Explain what could not be shown and how to look in the console."""
        super().__init__(
            f"Cannot rule out a {kind.value} labelled {label}: {_REASONS[why]}. "
            f"Nothing was released. In the {provider} console, search your "
            f"{kind.value}s for that exact label, including stopped ones; if "
            f"one exists, do not release this attempt until you have inspected "
            f"it. Releasing needs a complete listing that shows no such {kind.value}"
        )


def _next_step(found: ResourceId, kind: ResourceKind, home: str, command: str) -> str:
    """Offer removal only for a match on the attempt's own provider."""
    if found.provider != home:
        return f"it belongs to {found.provider}; check it in that provider's console"
    target = f"{found.provider}:{found.native_id}"
    return f"to remove it deliberately run `{command} destroy-{kind.value} {target}`"


def require_negative(
    lookup: Lookup, kind: ResourceKind, label: str, command: str
) -> None:
    """Return only after a complete listing showed no resource with this label.

    Raises LiveMatchError for an exact match and UnverifiedAbsenceError for any
    ambiguous, incomplete, hidden-name or failed observation.
    """
    found = lookup.observe(kind, label)
    if isinstance(found, CompleteNegative):
        return
    if isinstance(found, ExactMatch):
        step = _next_step(found.value, kind, lookup.provider, command)
        raise LiveMatchError(found.value, kind, label, step)
    if isinstance(found, Inconclusive):
        raise UnverifiedAbsenceError(lookup.provider, kind, label, found)
    assert_never(found)
