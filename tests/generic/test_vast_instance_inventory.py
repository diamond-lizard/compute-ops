#!/usr/bin/env python3
# Drive typed instance inventory through the existing offline transport.
"""A lookup must verify identity and require explicit SSH connection evidence."""

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_inventory import InstanceState
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
    Inconclusive,
)
from compute_ops.providers.base.provider_rates import PublishedRate, RateAvailability
from compute_ops.providers.base.provider_usage import TransferUsage
from compute_ops.providers.vast.instance_inventory import (
    find_instance_info,
    get_instance_info,
)

REF = ResourceId("vast", "19")
ROW: dict[str, object] = {
    "id": 19,
    "actual_status": "running",
    "label": "tool",
    "status_msg": " ready ",
    "start_date": 1,
    "ssh_host": "node.example",
    "ssh_port": 2210,
    "inet_down_cost": 0,
    "dph_total": 0.5,
}


def test_exact_instance_projects_reported_facts_and_zero_rate() -> None:
    raw = json.dumps({"instances": {**ROW, "ssh_user": "operator"}})
    transport = ScriptedTransport([ok(raw)])
    found = get_instance_info(scripted_client(transport), REF)
    assert isinstance(found, ExactMatch)
    assert found.value.ref == REF
    assert found.value.state is InstanceState.RUNNING
    assert found.value.message == " ready "
    assert found.value.started_at == datetime.fromtimestamp(1, UTC)
    assert found.value.bandwidth.inbound == PublishedRate(
        amount=Decimal(0), currency="USD", unit="GB"
    )
    assert found.value.bandwidth.outbound is RateAvailability.UNKNOWN
    assert found.value.compute_rate is RateAvailability.UNKNOWN
    assert found.value.transfer_usage == TransferUsage()


@pytest.mark.parametrize(
    "extra", [{}, {"ssh_user": "-oX"}, {"ssh_user": "operator", "ssh_port": True}]
)
def test_incomplete_or_ambiguous_endpoint_is_not_guessed(
    extra: dict[str, object],
) -> None:
    transport = ScriptedTransport([ok(json.dumps({"instances": {**ROW, **extra}}))])
    found = get_instance_info(scripted_client(transport), REF)
    assert isinstance(found, ExactMatch)
    assert found.value.endpoint is None


@pytest.mark.parametrize(
    "extra", [{"id": 20}, {"id": True}, {"id": 0}, {"id": -19}, {"id": "19"}]
)
def test_contradictory_or_unreadable_detail_is_not_absence(
    extra: dict[str, object],
) -> None:
    transport = ScriptedTransport([ok(json.dumps({"instances": {**ROW, **extra}}))])
    assert (
        get_instance_info(scripted_client(transport), REF)
        is Inconclusive.INCOMPLETE_INVENTORY
    )


def test_explicit_null_and_denied_detail_have_distinct_outcomes() -> None:
    transport = ScriptedTransport(
        [ok('{"instances":null}'), refused(403, "forbidden", "read denied")]
    )
    client = scripted_client(transport)
    assert get_instance_info(client, REF) == CompleteNegative()
    assert get_instance_info(client, REF) is Inconclusive.FAILED_READ


def test_label_observation_projects_only_a_complete_unique_match() -> None:
    row = json.dumps({"instances": [ROW], "total_instances": 1, "next_token": None})
    found = find_instance_info(scripted_client(ScriptedTransport([ok(row)])), "tool")
    assert isinstance(found, ExactMatch)
    assert found.value.ref == REF
    assert found.value.label == "tool"
