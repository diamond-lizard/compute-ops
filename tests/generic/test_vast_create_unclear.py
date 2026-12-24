#!/usr/bin/env python3
# Check that a create without a usable success or any reply stays unclear.
"""Scripted replies and transport; nothing is resent."""

import httpx
import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.provider_failures import (
    FailureCause,
    RejectionCertainty,
)
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_instances import create_instance


@pytest.mark.parametrize(
    "number",
    ["", "-5", '"42"', "42.0", "true", "null"],
    ids=["missing", "negative", "string", "float", "bool", "null"],
)
def test_success_without_a_positive_whole_number_is_unclear(number: str) -> None:
    field = f', "new_contract": {number}' if number else ""
    transport = ScriptedTransport([ok(f'{{"success": true{field}}}')])
    with pytest.raises(MalformedResponseError) as failure:
        create_instance(scripted_client(transport), 7, {})
    facts = failure.value.provider_failure
    assert facts.candidate_id is None
    assert facts.rejection is RejectionCertainty.UNKNOWN
    assert len(transport.requests) == 1


def test_a_create_timeout_is_unclear_and_never_resent() -> None:
    seen: list[httpx.Request] = []

    def stall(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        message = "timed out"
        raise httpx.ReadTimeout(message, request=request)

    with (
        open_transport(httpx.MockTransport(stall)) as transport,
        pytest.raises(AmbiguousOutcomeError) as failure,
    ):
        create_instance(scripted_client(transport), 7, {})
    facts = failure.value.provider_failure
    assert (facts.cause, facts.candidate_id) == (FailureCause.NETWORK, None)
    assert facts.rejection is RejectionCertainty.UNKNOWN
    assert len(seen) == 1
