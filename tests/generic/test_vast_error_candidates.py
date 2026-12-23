#!/usr/bin/env python3
# Check which create replies yield a candidate ID, with make pytest.
"""An error reply to an instance create keeps its number; nothing else does."""

import json
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.rental_adapter_runtime import provider_error
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import create_instance
from compute_ops.providers.vast.vast_volumes import create_volume

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient

SECRET = "SECRET-INSTANCE-KEY"


def failing(status: int, code: str) -> tuple[ScriptedTransport, VastClient]:
    body = {"success": False, "error": code, "msg": SECRET, "key": SECRET}
    reply = json.dumps({**body, "new_contract": 42}).encode()
    transport = ScriptedTransport([HttpResponse(status, reply)])
    return transport, scripted_client(transport)


@pytest.mark.parametrize(
    ("status", "code", "gone"),
    [
        (400, "invalid_args", False),
        (404, "no_such_ask", True),
        (410, "no_such_ask", True),
        (429, "no_such_ask", False),
        (500, "server", False),
    ],
)
def test_an_error_reply_keeps_only_its_number(
    status: int, code: str, *, gone: bool
) -> None:
    transport, client = failing(status, code)
    with pytest.raises(VastApiError) as failure:
        create_instance(client, 7, {})
    facts = failure.value.provider_failure
    assert (facts.candidate_id, facts.offer_gone) == ("42", gone)
    assert SECRET not in f"{facts} {provider_error(failure.value)}"
    assert len(transport.requests) == 1


@pytest.mark.parametrize("status", [400, 429, 500])
def test_a_volume_create_error_yields_no_candidate(status: int) -> None:
    _, client = failing(status, "invalid_args")
    with pytest.raises(VastApiError) as failure:
        create_volume(client, 7, 64, "attempt")
    assert failure.value.provider_failure.candidate_id is None
