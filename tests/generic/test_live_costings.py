#!/usr/bin/env python3
# Check how live resources are costed from accepted prices with make pytest.
"""Test matching live resource listings to accepted prices and provider data."""

from decimal import Decimal

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, refused
from report_support import NOW

from compute_ops.core.reconcile_types import ResourceView
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_observation import Inconclusive
from compute_ops.providers.vast.cost_report import entry_of, live_costings
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.report_instance_source import VastReportSource
from compute_ops.providers.vast.restored_status import InstanceUnobservedError

PRICE = Decimal("0.3")
NINE = ResourceId("vast", "9")
VOLUME_55 = ResourceId("vast", "55")
ANSWER = (
    '{"instances": {"id": 9, "start_date": 1787000000.0, '
    '"inet_down_cost": 0.0025, "inet_up_cost": 0.0015625}}'
)


def test_an_entry_names_what_a_resource_is_and_where_it_sits() -> None:
    view = ResourceView(ResourceKind.VOLUME, "volume", VOLUME_55, 3)
    assert entry_of(view) == {
        "kind": "volume",
        "label": "volume",
        "machine_id": 3,
        "vast_id": "55",
    }


def test_live_instances_are_costed_while_volumes_consume_no_call() -> None:
    transport = ScriptedTransport([HttpResponse(200, ANSWER.encode())])
    entries = live_costings(
        VastReportSource(scripted_client(transport)),
        (
            ResourceView(ResourceKind.INSTANCE, "instance-9", NINE, 6, PRICE),
            ResourceView(ResourceKind.VOLUME, "volume", VOLUME_55, 3),
        ),
        NOW,
    )
    assert entries[0]["machine_id"] == 6
    assert entries[0]["price_per_hour"] == float(PRICE)
    estimate = entries[0]["cost_estimate"]
    assert isinstance(estimate, str)
    assert "bandwidth at $2.56/TB down and $1.60/TB up" in estimate
    assert entries[1] == {
        "kind": "volume",
        "label": "volume",
        "machine_id": 3,
        "vast_id": "55",
    }
    assert len(transport.requests) == 1


def test_an_instance_without_accepted_terms_is_listed_unpriced() -> None:
    transport = ScriptedTransport([HttpResponse(200, ANSWER.encode())])
    view = ResourceView(ResourceKind.INSTANCE, "instance-9", NINE, 6)
    (entry,) = live_costings(VastReportSource(scripted_client(transport)), (view,), NOW)
    assert not {"price_per_hour", "cost_estimate"} & entry.keys()


def test_an_instance_dropped_between_listing_and_read_shows_no_cost() -> None:
    transport = ScriptedTransport([HttpResponse(200, b'{"instances": null}')])
    view = ResourceView(ResourceKind.INSTANCE, "instance-9", NINE, 6, PRICE)
    entries = live_costings(VastReportSource(scripted_client(transport)), (view,), NOW)
    assert entries[0] == {
        "kind": "instance",
        "label": "instance-9",
        "machine_id": 6,
        "vast_id": "9",
    }
    assert len(transport.requests) == 1


def test_an_instance_that_could_not_be_read_is_not_taken_for_a_dropped_one() -> None:
    transport = ScriptedTransport([refused(403, "forbidden", "not allowed")])
    view = ResourceView(ResourceKind.INSTANCE, "instance-9", NINE, 6, PRICE)
    with pytest.raises(InstanceUnobservedError) as raised:
        live_costings(VastReportSource(scripted_client(transport)), (view,), NOW)
    assert raised.value.why is Inconclusive.FAILED_READ


def test_a_record_for_another_instance_is_never_costed_as_this_one() -> None:
    other = ANSWER.replace('"id": 9', '"id": 10').encode()
    transport = ScriptedTransport([HttpResponse(200, other)])
    view = ResourceView(ResourceKind.INSTANCE, "instance-9", NINE, 6, PRICE)
    with pytest.raises(InstanceUnobservedError) as raised:
        live_costings(VastReportSource(scripted_client(transport)), (view,), NOW)
    assert raised.value.why is Inconclusive.INCOMPLETE_INVENTORY
