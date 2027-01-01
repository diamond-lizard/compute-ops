#!/usr/bin/env python3
# Imported by the rental adapter runtime: send the one create for a volume order.
"""Offer, size and name come from the recorded attempt; nothing is replayed."""

from typing import TYPE_CHECKING

from compute_ops.core.create_attempt_types import Claimed
from compute_ops.core.native_ids import native_text
from compute_ops.core.state.terms import VolumeTerms
from compute_ops.core.unidentified_reply import Unidentified
from compute_ops.providers.vast.rental_adapter_requests import OrderError, whole
from compute_ops.providers.vast.vast_volumes import create_volume_reply

if TYPE_CHECKING:
    from compute_ops.core.rent_orders import VolumeOrder
    from compute_ops.providers.vast.vast_client import VastClient


def send_ordered_volume(
    client: VastClient, order: VolumeOrder
) -> Claimed | Unidentified:
    """Check the order against the accepted plan, then send the one create.

    The ID a reply names is only claimed, for the listing to prove.
    """
    attempt, choice = order.attempt, order.plan.volume
    terms = attempt.quote.terms
    same = choice is not None and choice.terms == attempt.quote
    if not (same and isinstance(terms, VolumeTerms)):
        message = "the volume order differs from the accepted terms"
        raise OrderError(message)
    offer = whole(attempt.quote.handle, "the offer")
    made, shown = create_volume_reply(client, offer, terms.requested_gb, attempt.label)
    return Unidentified(shown) if made is None else Claimed(native_text(made))
