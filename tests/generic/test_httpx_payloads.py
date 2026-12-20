"""Run strict wire decoding through responses returned by the real HTTPX layer."""

from decimal import Decimal

import httpx
import pytest
from fake_client import scripted_client

from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.offer_lookup import look_up_offer
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_instances import create_instance
from compute_ops.providers.vast.vast_volumes import list_volumes

PRICE = Decimal("0.12345678901234567890123456789")


def test_additive_fields_are_allowed_and_prices_are_not_rounded() -> None:
    body = (
        b'{"offers":[{"id":7,"machine_id":20,"num_gpus":1,"gpu_ram":24576,'
        b'"dph_total":0.12345678901234567890123456789,"extra":{"new":true}}]}'
    )
    backend = httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    with open_transport(backend) as transport:
        offer = look_up_offer(scripted_client(transport), 7, 64)
    assert offer.price_per_hour == PRICE


@pytest.mark.parametrize(
    "body",
    [
        b"not JSON",
        b"\xff",
        b'{"new_contract": NaN}',
        b'{"new_contract": Infinity}',
        b'{"new_contract": "7"}',
        b'{"new_contract": true}',
        b'{"new_contract": 7.0}',
    ],
)
def test_malformed_create_reply_is_not_replayed_or_treated_as_refusal(
    body: bytes,
) -> None:
    seen: list[httpx.Request] = []

    def malformed(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=body)

    with (
        open_transport(httpx.MockTransport(malformed)) as transport,
        pytest.raises(MalformedResponseError),
    ):
        create_instance(scripted_client(transport), 7, {})
    assert len(seen) == 1


def test_malformed_inventory_entry_does_not_become_a_successful_empty_list() -> None:
    backend = httpx.MockTransport(
        lambda _: httpx.Response(200, json={"volumes": [None]})
    )
    with (
        open_transport(backend) as transport,
        pytest.raises(MalformedResponseError, match="list of records"),
    ):
        list_volumes(scripted_client(transport))
