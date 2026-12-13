"""Tests for what an instance has cost, said wherever status is reported."""

from pathlib import Path

from fake_client import scripted_client
from fake_transport import ScriptedTransport

from vast_engine.cost_report import (
    accepted_price,
    cost_fields,
    entry_of,
    live_costings,
    started_at,
)
from vast_engine.http_types import HttpResponse
from vast_engine.reconcile_types import ResourceView
from vast_engine.record_store import save_record
from vast_engine.state_records import InstanceRecord

PRICE = 0.3
NOW = 1_787_007_200.0
TWO_HOURS_AGO = 1_787_000_000.0
ANSWER = (
    '{"instances": {"id": 9, "start_date": 1787000000.0, '
    '"inet_down_cost": 0.0025, "inet_up_cost": 0.0015625}}'
)


def areas(tmp_path: Path) -> list[Path]:
    """Return both workflows' state directories under one temporary root."""
    return [tmp_path / "development", tmp_path / "production"]


def record_instance(area: Path, vast_id: int) -> None:
    """Record one claimed instance, at the accepted price, in one area."""
    save_record(
        area,
        InstanceRecord(
            attempt_id=f"attempt-{vast_id}",
            label=f"speakjump_ops_a{vast_id}",
            offer_id=5,
            price_per_hour=PRICE,
            vast_id=vast_id,
        ),
    )


def test_a_start_time_must_be_a_real_number_to_count() -> None:
    assert started_at({"start_date": TWO_HOURS_AGO}) == TWO_HOURS_AGO
    assert started_at({"start_date": True}) is None
    assert started_at({"start_date": "recently"}) is None
    assert started_at({}) is None


def test_the_estimate_pairs_price_with_the_time_vast_ai_reported() -> None:
    fields = cost_fields(PRICE, {"start_date": TWO_HOURS_AGO}, NOW)
    assert fields["price_per_hour"] == PRICE
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "2.0h" in estimate
    assert "$0.60 so far" in estimate


def test_published_rates_reach_the_estimate_from_the_record() -> None:
    fields = cost_fields(
        PRICE,
        {
            "start_date": TWO_HOURS_AGO,
            "inet_down_cost": 0.0025,
            "inet_up_cost": 0.0015625,
        },
        NOW,
    )
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in estimate


def test_a_record_without_rates_keeps_the_estimate_original() -> None:
    fields = cost_fields(PRICE, {"start_date": TWO_HOURS_AGO}, NOW)
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at" not in estimate


def test_no_accepted_price_means_nothing_is_estimated() -> None:
    assert cost_fields(None, {"start_date": TWO_HOURS_AGO}, NOW) == {}


def test_no_reported_start_time_leaves_the_price_alone() -> None:
    assert cost_fields(PRICE, {}, NOW) == {"price_per_hour": PRICE}


def test_a_future_start_time_has_cost_nothing_yet() -> None:
    fields = cost_fields(PRICE, {"start_date": NOW + 3600.0}, NOW)
    estimate = fields["cost_estimate"]
    assert isinstance(estimate, str)
    assert "$0.00 so far" in estimate


def test_either_workflow_record_holds_the_accepted_price(tmp_path: Path) -> None:
    development, production = areas(tmp_path)
    record_instance(development, 8)
    record_instance(production, 9)
    assert accepted_price(areas(tmp_path), 8) == PRICE
    assert accepted_price(areas(tmp_path), 9) == PRICE


def test_an_instance_nobody_claims_has_no_accepted_price(tmp_path: Path) -> None:
    assert accepted_price(areas(tmp_path), 7) is None


def test_an_entry_names_what_a_resource_is_and_where_it_sits() -> None:
    view = ResourceView("volume", "speakjump_ops_v", vast_id=55, machine_id=3)
    assert entry_of(view) == {
        "kind": "volume",
        "label": "speakjump_ops_v",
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
            ResourceView("instance", "speakjump_ops_a9", vast_id=9, machine_id=6),
            ResourceView("volume", "speakjump_ops_v", vast_id=55, machine_id=3),
        ),
        NOW,
    )
    assert entries[0]["machine_id"] == 6
    estimate = entries[0]["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in estimate
    assert entries[1] == {
        "kind": "volume",
        "label": "speakjump_ops_v",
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
        (ResourceView("instance", "speakjump_ops_a9", vast_id=9, machine_id=6),),
        NOW,
    )
    assert entries[0] == {
        "kind": "instance",
        "label": "speakjump_ops_a9",
        "machine_id": 6,
        "vast_id": 9,
    }
    assert len(transport.requests) == 1
