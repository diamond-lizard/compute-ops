#!/usr/bin/env python3
# Check lookups still find an instance in an unlisted state, with make pytest.
"""Label search, adoption and settlement all treat such an instance as live."""

import json
from typing import TYPE_CHECKING

import pytest
from adoption_support import LABEL
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from fake_waiting import FakeClock, instant_waiting
from settle_attempt_support import Operator, access_to, pending, status
from vast_adoption_support import listing, row

from compute_ops.core.settle_attempt import Request
from compute_ops.core.settlement_refusals import LiveMatchError
from compute_ops.core.state.attempts import AttemptStatus
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_inventory import InstanceState
from compute_ops.providers.base.provider_observation import ExactMatch
from compute_ops.providers.vast.adoption_port import VastAdoptionPort
from compute_ops.providers.vast.instance_inventory import find_instance_info
from compute_ops.providers.vast.settle_flow import settle_vast_attempt

if TYPE_CHECKING:
    from pathlib import Path

ODD: dict[str, object] = {"actual_status": "hibernating"}


def _odd(label: str = LABEL) -> str:
    return listing([{**row(19, label), **ODD}], 1)


def _client(*answers: str) -> ScriptedTransport:
    return ScriptedTransport([ok(text) for text in answers])


def test_a_uniquely_labelled_instance_in_an_unlisted_state_is_found() -> None:
    found = find_instance_info(scripted_client(_client(_odd())), LABEL)
    assert isinstance(found, ExactMatch)
    assert found.value.ref == ResourceId("vast", "19")
    assert found.value.state is InstanceState.UNKNOWN


def test_adoption_reads_it_by_id_and_by_label() -> None:
    one = json.dumps({"instances": {**row(19), **ODD}})
    port = VastAdoptionPort(scripted_client(_client(one, _odd())))
    target = Target(ResourceId("vast", "19"), ResourceKind.INSTANCE, LABEL)
    assert port.find(ResourceKind.INSTANCE, "19") == ExactMatch(target)
    assert port.find_label(ResourceKind.INSTANCE, LABEL) == ExactMatch(target)


def test_settlement_reports_it_live_and_releases_nothing(tmp_path: Path) -> None:
    bound, attempt = pending(tmp_path)
    access, _ = access_to(bound)
    transport, operator = _client(_odd(attempt.label)), Operator()
    waiting = instant_waiting(FakeClock())
    request = Request(attempt.attempt_id, operator.confirmation(), waiting)
    with pytest.raises(LiveMatchError, match="instance vast:19"):
        settle_vast_attempt(scripted_client(transport), access, request)
    assert operator.asked == 0
    assert [sent.method for sent in transport.requests] == ["GET"]
    assert status(bound.root, attempt.attempt_id) is AttemptStatus.UNCLEAR
