"""Checking a named offer before any money is spent on it.

Naming an offer directly bypasses the search that would have excluded an
unsuitable one, so the same two checks are made again here. Neither overrules
the operator's judgement about cost: an interruptible offer would lose a run
outright when someone outbid it, and an undersized one cannot run the work at
all, so either would waste the rental it was about to pay for.
"""

from http import HTTPStatus
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.vast.offer_query import Requirement
    from compute_ops.providers.vast.offers import Offer
    from compute_ops.providers.vast.vast_errors import ApiStatusError

# vast.ai answers an accepted offer that has just been taken with one of these,
# and names the offer in its own error code.
OFFER_GONE_STATUSES = frozenset({404, 410})
OFFER_GONE_CODE = "no_such_ask"


class OfferUnsuitableError(Exception):
    """Raised when a named offer cannot do the work it was named for."""

    def __init__(self, offer_id: int, reason: str) -> None:
        """Record which offer was refused, and exactly why."""
        self.offer_id = offer_id
        self.reason = reason
        super().__init__(f"offer {offer_id} cannot be used: {reason}")


class OfferGoneError(Exception):
    """Raised when a named offer is no longer on the marketplace.

    Marketplace inventory is live, and the gap between searching and naming is
    however long the operator took to decide, so this is an ordinary outcome
    rather than an exceptional one. Nothing is retried and nothing is
    substituted: which offer to try instead is the operator's decision.
    """

    def __init__(self, offer_id: int) -> None:
        """Record which offer has gone."""
        self.offer_id = offer_id
        message = (
            f"offer {offer_id} is no longer available; nothing has been rented "
            f"and no other offer has been substituted. Search again and name "
            f"another offer if you still want one"
        )
        super().__init__(message)


def is_offer_gone(error: ApiStatusError) -> bool:
    """Return whether a refusal reports the offer itself as no longer available.

    The code is usually the offer's own; a documented 404 reports a general code
    and names it in the message instead. Neither form proves that a create had
    no effect.
    """
    if error.error_code == OFFER_GONE_CODE:
        return error.status in OFFER_GONE_STATUSES
    named = error.error_code == "invalid_args" and OFFER_GONE_CODE in error.detail
    return named and error.status == HTTPStatus.NOT_FOUND


def check_offer(offer: Offer, requirement: Requirement) -> None:
    """Refuse an offer that is interruptible or too small for the work."""
    if offer.interruptible:
        raise OfferUnsuitableError(
            offer.offer_id,
            "it is interruptible or bid-priced, and a run on it would simply be "
            "lost if someone outbid it",
        )
    check_size(offer, requirement)


def check_size(offer: Offer, requirement: Requirement) -> None:
    """Refuse an offer smaller than the work it was named for requires."""
    if offer.gpu_count < requirement.gpu_count:
        raise OfferUnsuitableError(
            offer.offer_id,
            f"it has {offer.gpu_count} GPUs, and {requirement.gpu_count} are needed",
        )
    if offer.gpu_ram_gb < requirement.gpu_ram_gb:
        raise OfferUnsuitableError(
            offer.offer_id,
            f"each GPU has {offer.gpu_ram_gb:.0f}GB, and "
            f"{requirement.gpu_ram_gb:.0f}GB per GPU are needed",
        )
