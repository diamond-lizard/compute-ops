"""Provider failure facts and the core's transport retry policy."""

from dataclasses import dataclass, field
from enum import StrEnum

from compute_ops.providers.base.call_kinds import CallKind


class FailureCause(StrEnum):
    """Why a provider operation failed, independent of whether it took effect."""

    RATE_LIMIT = "rate_limit"
    SERVER = "server"
    NETWORK = "network"
    UNREADABLE_RESPONSE = "unreadable_response"
    AUTH = "auth"
    INSUFFICIENT_FUNDS = "insufficient_funds"
    ACCESS_DENIED = "access_denied"
    OWNER_PROOF_UNAVAILABLE = "owner_proof_unavailable"
    OTHER = "other"


class RejectionCertainty(StrEnum):
    """Whether provider evidence rules out an effect from this dispatch."""

    PROVEN_REJECTED = "proven_rejected"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ProviderFailure:
    """Facts classified by the provider; missing proof defaults to uncertainty.

    ``offer_gone`` says the reply reported the offer as gone. ``candidate_id`` is
    the one value kept from a damaged create reply. Neither proves anything.
    ``shown`` is what the provider sent back, for the operator's eyes only: it
    may hold a secret, so it is neither compared nor written in a repr, and no
    state, report or error message may take it.
    """

    cause: FailureCause
    rejection: RejectionCertainty = RejectionCertainty.UNKNOWN
    offer_gone: bool = False
    candidate_id: str | None = None
    shown: str | None = field(default=None, compare=False, repr=False)


def is_retryable(kind: CallKind, failure: ProviderFailure) -> bool:
    """Decide replay eligibility; every destroy uses its dedicated budget."""
    if kind is CallKind.READ:
        return failure.cause in (
            FailureCause.RATE_LIMIT,
            FailureCause.SERVER,
            FailureCause.NETWORK,
        )
    return (
        kind is CallKind.CREATE
        and failure.cause is FailureCause.RATE_LIMIT
        and failure.rejection is RejectionCertainty.PROVEN_REJECTED
    )
