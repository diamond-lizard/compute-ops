#!/usr/bin/env python3
# Check how live resources are matched to accepted prices with make pytest.
"""Test matching live resource listings to accepted prices and provider data."""

from pathlib import Path

from fake_client import scripted_client
from fake_preview import NOW, areas, record_instance
from fake_transport import ScriptedTransport

from vast_engine.cost_report import accepted_price, entry_of, live_costings
from vast_engine.http_types import HttpResponse
from vast_engine.reconcile_types import ResourceView

PRICE = 0.3
ANSWER = (
    '{"instances": {"id": 9, "start_date": 1787000000.0, '
    '"inet_down_cost": 0.0025, "inet_up_cost": 0.0015625}}'
)


def test_either_workflow_record_holds_the_accepted_price(tmp_path: Path) -> None:
    development, production = areas(tmp_path)
    record_instance(development, 8)
    record_instance(production, 9)
    assert accepted_price(areas(tmp_path), 8) == PRICE
    assert accepted_price(areas(tmp_path), 9) == PRICE


def test_an_instance_nobody_claims_has_no_accepted_price(tmp_path: Path) -> None:
    assert accepted_price(areas(tmp_path), 7) is None


def test_an_entry_names_what_a_resource_is_and_where_it_sits() -> None:
    view = ResourceView("volume", "volume", vast_id=55, machine_id=3)
    assert entry_of(view) == {
        "kind": "volume",
        "label": "volume",
        "machine_id": 3,
        "vast_id": 55,
    }


def test_live_instances_are_costed_while_volumes_consume_no_call(
    tmp_path: Path,
) -> None:
    record_instance(areas(tmp_path)[0], 9)
    transport = ScriptedTransport([HttpResponse(200, ANSWER)])
    entries = live_costings(
        scripted_client(transport),
        areas(tmp_path),
        (
            ResourceView("instance", "instance-9", vast_id=9, machine_id=6),
            ResourceView("volume", "volume", vast_id=55, machine_id=3),
        ),
        NOW,
    )
    assert entries[0]["machine_id"] == 6
    estimate = entries[0]["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in estimate
    assert entries[1] == {
        "kind": "volume",
        "label": "volume",
        "machine_id": 3,
        "vast_id": 55,
    }
    assert len(transport.requests) == 1


def test_an_instance_dropped_between_listing_and_read_shows_no_cost(
    tmp_path: Path,
) -> None:
    record_instance(areas(tmp_path)[0], 9)
    transport = ScriptedTransport([HttpResponse(200, '{"instances": null}')])
    entries = live_costings(
        scripted_client(transport),
        areas(tmp_path),
        (ResourceView("instance", "instance-9", vast_id=9, machine_id=6),),
        NOW,
    )
    assert entries[0] == {
        "kind": "instance",
        "label": "instance-9",
        "machine_id": 6,
        "vast_id": 9,
    }
    assert len(transport.requests) == 1
