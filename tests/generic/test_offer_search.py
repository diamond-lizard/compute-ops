import json
from decimal import Decimal

from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.offer_query import OfferFilters, Requirement
from compute_ops.providers.vast.offer_search import find_offers, find_volume_offers

CHEAP: dict[str, object] = {
    "id": 2,
    "machine_id": 20,
    "num_gpus": 1,
    "gpu_ram": 24576,
    "dph_total": 0.2,
    "inet_down_cost": 0.0025,
    "inet_up_cost": 0.0015625,
}
DEAR: dict[str, object] = {
    "id": 1,
    "machine_id": 10,
    "num_gpus": 2,
    "gpu_ram": 49152,
    "dph_total": 0.9,
}


def needing(gpu_count: int = 1, gpu_ram_gb: float = 12.0) -> Requirement:
    """Return what the work needs of a machine."""
    return Requirement(gpu_count=gpu_count, gpu_ram_gb=gpu_ram_gb, disk_gb=64)


def answer(*offers: dict[str, object]) -> str:
    """Return a search answer holding the given offers."""
    return json.dumps({"offers": list(offers)})


def sent_query(transport: ScriptedTransport) -> dict[str, object]:
    """Return the query the search actually sent."""
    body = transport.requests[0].body
    assert body is not None
    parsed: dict[str, object] = json.loads(body)
    return parsed


def test_every_qualifying_offer_is_reported_with_its_price() -> None:
    transport = ScriptedTransport([ok(answer(DEAR, CHEAP))])
    offers = find_offers(scripted_client(transport), needing())
    priced = [(offer.offer_id, offer.price_per_hour) for offer in offers]
    assert priced == [(2, Decimal("0.2")), (1, Decimal("0.9"))]


def test_ordering_is_information_and_nothing_is_selected() -> None:
    transport = ScriptedTransport([ok(answer(DEAR, CHEAP))])
    offers = find_offers(scripted_client(transport), needing())
    assert offers[0].machine_id == 20
    assert len(offers) == 2


def test_the_size_the_work_needs_always_applies() -> None:
    transport = ScriptedTransport([ok(answer(CHEAP))])
    find_offers(scripted_client(transport), needing(2, 21.0))
    query = sent_query(transport)
    assert query["num_gpus"] == {"gte": 2}
    assert query["gpu_ram"] == {"gte": 21504}
    assert query["allocated_storage"] == 64
    assert query["type"] == "ondemand"


def test_a_search_restricted_to_one_machine_considers_only_that_machine() -> None:
    transport = ScriptedTransport([ok(answer(CHEAP))])
    filters = OfferFilters(machine_id=20)
    find_offers(scripted_client(transport), needing(), filters)
    assert sent_query(transport)["machine_id"] == {"eq": 20}


def test_offers_on_the_machine_holding_a_volume_are_marked() -> None:
    transport = ScriptedTransport([ok(answer(DEAR, CHEAP))])
    offers = find_offers(scripted_client(transport), needing(), None, 20)
    marked = {offer.offer_id: offer.on_volume_machine for offer in offers}
    assert marked == {2: True, 1: False}


def test_volume_capacity_is_only_looked_for_on_the_machine_concerned() -> None:
    transport = ScriptedTransport([ok('{"offers": [{"id": 5, "machine_id": 20}]}')])
    find_volume_offers(scripted_client(transport), 20, 128)
    wanted = {"machine_id": {"eq": 20}, "allocated_storage": 128}
    assert sent_query(transport) == wanted


def test_published_rates_travel_and_absent_ones_stay_none() -> None:
    transport = ScriptedTransport([ok(answer(DEAR, CHEAP))])
    found = find_offers(scripted_client(transport), needing())
    parsed = {offer.offer_id: offer for offer in found}
    assert parsed[2].inet_down_cost == Decimal("0.0025")
    assert parsed[2].inet_up_cost == Decimal("0.0015625")
    assert parsed[1].inet_down_cost is None
    assert parsed[1].inet_up_cost is None
