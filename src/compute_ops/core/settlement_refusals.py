#!/usr/bin/env python3
# Word why a settlement is refused: a live match, a candidate or no proof.
"""Each refusal released and destroyed nothing, and says what would be needed."""

from typing import TYPE_CHECKING, Final

from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_observation import Inconclusive, Unlabelled

if TYPE_CHECKING:
    from compute_ops.core.candidate_evidence import CandidateStands
    from compute_ops.providers.base.identity import ResourceId

_REASONS: Final = {
    Inconclusive.LABELS_UNAVAILABLE: "the listing reports resources without names",
    Inconclusive.AMBIGUOUS_MATCH: "several resources carry that label",
    Inconclusive.INCOMPLETE_INVENTORY: "the listing is incomplete or hides names",
    Inconclusive.FAILED_READ: "the provider could not be read",
}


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


class CandidateStandsError(Exception):
    """Raised when the attempt's candidate is live, unreadable or contradicted."""

    def __init__(
        self, stands: CandidateStands, label: str, named: str, dismiss: str = ""
    ) -> None:
        """Name the candidate and its label state; ``named`` adds other facts.

        ``dismiss`` is the command whose interactive answer can set it aside.
        """
        self.stands = stands
        console = f"{stands.candidate.provider.capitalize()} console"
        advice = (
            f". If it is this rental's own {stands.kind.value}, give it the exact "
            f"label {label} in the {console} so that the next check identifies it"
        )
        if dismiss:
            advice += (
                f". If it is not, `{dismiss}` at a terminal offers to dismiss it "
                f"once the listing is complete"
            )
        # Renaming helps only where a listing is known to return the name.
        volume = stands.kind is ResourceKind.VOLUME
        if stands.labelled or stands.contradicted or volume:
            advice = ""
        super().__init__(
            f"Cannot release the attempt labelled {label}: {stands.describe()}"
            f"{named}. Nothing was released or destroyed. Inspect it in the "
            f"{console}; releasing needs the candidate to be absent and a complete "
            f"listing without that label{advice}"
        )


class UnverifiedAbsenceError(Exception):
    """Raised when a lookup cannot prove that no resource carries the label."""

    def __init__(
        self,
        provider: str,
        kind: ResourceKind,
        label: str,
        why: Inconclusive | Unlabelled,
    ) -> None:
        """Explain what could not be shown and how to look in the console."""
        named = why.describe(provider) if isinstance(why, Unlabelled) else None
        reason = _REASONS[why] if isinstance(why, Inconclusive) else named
        super().__init__(
            f"Cannot rule out a {kind.value} labelled {label}: {reason}. "
            f"Nothing was released. In the {provider} console, search your "
            f"{kind.value}s for that exact label, including stopped ones; if "
            f"one exists, do not release this attempt until you have inspected "
            f"it. Releasing needs a complete listing that shows no such {kind.value}"
        )
