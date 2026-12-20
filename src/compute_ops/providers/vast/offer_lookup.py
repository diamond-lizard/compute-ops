"""Looking one operator-named offer up again, just before renting it.

Naming an offer bypasses whatever search found it, so the same facts are
established once more from the marketplace itself --- and because vast.ai
quotes storage with the price, the question carries the configured disk,
so that what is confirmed is what will be charged.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.offer_validation import OfferGoneError
from compute_ops.providers.vast.offers import Offer, as_offer
from compute_ops.providers.vast.vast_offers import search_offers

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient


def look_up_offer(client: VastClient, offer_id: int, disk_gb: int) -> Offer:
    """Return one specific offer, quoted for the disk it will actually get.

    Asked for by ``ask_contract_id`` rather than by ``id``: vast.ai's search
    accepts an ``id`` filter but matches something other than the identifier it
    reports back, so asking that way finds nothing even for an offer listed a
    moment earlier. The answer is checked against the identifier asked for, so
    a filter that ever matched something else could not pass unnoticed.

    The configured disk travels with the question, because vast.ai quotes
    storage with the price: without it, the confirmation would name a
    different price than the search did, and neither would be the price of
    the instance actually created.

    Interruptible offers are deliberately not filtered out here. One named by
    the operator must be found in order to be refused, and an offer that was
    quietly absent would be reported as gone, which is a different thing.
    """
    found = search_offers(
        client,
        {
            "ask_contract_id": {"eq": offer_id},
            "allocated_storage": disk_gb,
            "limit": 5,
        },
    )
    exact = [record for record in found if record.get("id") == offer_id]
    if not exact:
        raise OfferGoneError(offer_id)
    return as_offer(exact[0])
