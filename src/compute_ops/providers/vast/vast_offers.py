"""Searching vast.ai's marketplace for GPU offers, and for volume capacity.

Both searches only read, so both are always safe to try again. Neither decides
anything: the filters are the caller's to assemble and the offers come back as
vast.ai reports them, in full, for something further up to present and for the
operator to choose from.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_payloads import Record, records_under

if TYPE_CHECKING:
    from collections.abc import Mapping

    from compute_ops.providers.vast.vast_client import VastClient

OFFER_SEARCH_PATH = "/api/v0/bundles/"
VOLUME_OFFER_SEARCH_PATH = "/api/v0/volumes/search/"


def search_offers(client: VastClient, query: Mapping[str, object]) -> list[Record]:
    """Return the marketplace offers matching a query, as vast.ai reports them.

    The query is passed through exactly as given. Asking only for steady,
    on-demand pricing belongs to whatever builds a search, not here: looking up
    one named offer must be able to find an interruptible one in order to refuse
    it, which a search that never returned one could not do.
    """
    description = "search vast.ai's marketplace offers"
    call = ApiCall(
        CallKind.READ,
        "POST",
        OFFER_SEARCH_PATH,
        description,
        payload=dict(query),
    )
    return records_under(client.perform(call), "offers", description)


def search_volume_offers(
    client: VastClient,
    query: Mapping[str, object],
) -> list[Record]:
    """Return the volume offers matching a query.

    A volume can only ever be attached to an instance on the machine it was
    created on, so a search for volume capacity is usually narrowed to one
    machine by the caller.
    """
    description = "search vast.ai's volume offers"
    call = ApiCall(
        CallKind.READ,
        "POST",
        VOLUME_OFFER_SEARCH_PATH,
        description,
        payload=dict(query),
    )
    return records_under(client.perform(call), "offers", description)
