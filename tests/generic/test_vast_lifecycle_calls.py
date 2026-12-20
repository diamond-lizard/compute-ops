"""Tests for the instance and volume lifecycle calls."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_instance_listing import list_instances
from compute_ops.providers.vast.vast_instances import (
    create_instance,
    destroy_instance,
    get_instance,
)
from compute_ops.providers.vast.vast_volumes import (
    create_volume,
    destroy_volume,
    find_volume,
)

VOLUMES = '{"volumes": [{"id": 4242, "machine_id": 888}, {"id": 99, "machine_id": 1}]}'


def sent_body(transport: ScriptedTransport, index: int = 0) -> dict[str, object]:
    """Return the JSON body of one request the client actually sent."""
    body = transport.requests[index].body
    assert body is not None
    parsed: dict[str, object] = json.loads(body)
    return parsed


def test_creating_an_instance_accepts_exactly_the_offer_it_was_given() -> None:
    transport = ScriptedTransport([ok('{"success": true, "new_contract": 4242}')])
    shape = {"image": "pytorch/pytorch:2.4.1", "disk": 64, "label": "example-tool/a"}
    assert create_instance(scripted_client(transport), 12345678, shape) == 4242
    assert transport.requests[0].url.endswith("/api/v0/asks/12345678/")
    assert sent_body(transport) == shape


def test_an_instance_is_read_back_from_under_its_plural_key() -> None:
    transport = ScriptedTransport([ok('{"instances": {"id": 4242, "machine_id": 8}}')])
    found = get_instance(scripted_client(transport), 4242)
    assert found is not None
    assert found["machine_id"] == 8


def test_an_identifier_nothing_answers_for_comes_back_as_none() -> None:
    transport = ScriptedTransport([ok('{"instances": null}')])
    assert get_instance(scripted_client(transport), 1) is None


def test_an_unrecognised_answer_shape_stays_a_refused_answer() -> None:
    transport = ScriptedTransport([ok('{"instances": [4242]}')])
    with pytest.raises(MalformedResponseError):
        get_instance(scripted_client(transport), 4242)


def test_destroying_an_instance_asks_for_exactly_that_instance() -> None:
    transport = ScriptedTransport([ok()])
    destroy_instance(scripted_client(transport), 4242)
    assert transport.requests[0].method == "DELETE"
    assert transport.requests[0].url.endswith("/api/v0/instances/4242/")


def test_listing_instances_follows_every_page_to_the_end() -> None:
    first = '{"instances": [{"id": 1}], "next_token": "more"}'
    second = '{"instances": [{"id": 2}], "next_token": null}'
    transport = ScriptedTransport([ok(first), ok(second)])
    label = {"label": {"eq": "example-tool/abc"}}
    found = list_instances(scripted_client(transport), label)
    assert [instance["id"] for instance in found] == [1, 2]
    assert "select_filters" in transport.requests[0].url
    assert "after_token=more" in transport.requests[1].url


def test_creating_a_volume_reports_the_name_vast_ai_gave_it() -> None:
    answer = '{"success": true, "volume_name": "V.20118481"}'
    transport = ScriptedTransport([ok(answer)])
    assert create_volume(scripted_client(transport), 333333, 128) == "V.20118481"
    assert sent_body(transport) == {"id": 333333, "size": 128}


def test_a_volume_is_found_by_looking_through_what_the_account_has() -> None:
    transport = ScriptedTransport([ok(VOLUMES), ok(VOLUMES)])
    client = scripted_client(transport)
    assert find_volume(client, 4242) == {"id": 4242, "machine_id": 888}
    assert find_volume(client, 5) is None


def test_deleting_a_volume_names_it_in_the_body_vast_ai_expects() -> None:
    transport = ScriptedTransport([ok()])
    destroy_volume(scripted_client(transport), 4242)
    assert transport.requests[0].method == "DELETE"
    assert sent_body(transport) == {"id": 4242}
