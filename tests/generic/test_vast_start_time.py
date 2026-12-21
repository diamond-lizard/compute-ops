"""A start time counts only when vast.ai reports a real number."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.vast.instance_inventory import get_instance_info
from compute_ops.providers.vast.instance_start import started_at

STAMP = 1_787_000_000.0


def test_a_start_time_must_be_a_real_number_to_count() -> None:
    assert started_at({"start_date": STAMP}) == STAMP
    assert started_at({"start_date": True}) is None
    assert started_at({"start_date": "recently"}) is None
    assert started_at({}) is None


@pytest.mark.parametrize("stamp", [True, "recently", None])
def test_an_unusable_start_time_stays_unknown_in_the_observation(
    stamp: object,
) -> None:
    row = {"id": 19, "actual_status": "running", "start_date": stamp}
    transport = ScriptedTransport([ok(json.dumps({"instances": row}))])
    found = get_instance_info(scripted_client(transport), ResourceId("vast", "19"))
    assert isinstance(found, ExactMatch)
    assert found.value.started_at is None
