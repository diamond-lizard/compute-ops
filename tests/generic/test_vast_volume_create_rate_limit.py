#!/usr/bin/env python3
# Check a rate-limited Vast volume create is never repeated, with make pytest.
"""A 429 proves nothing about the create, so it stays unclear and unsent again."""

import json
from urllib.parse import urlsplit

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.base.provider_failures import (
    FailureCause,
    RejectionCertainty,
)
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_volumes import create_volume

SAID = "API requests too frequent endpoint threshold=5.5"
CODED = {"success": False, "error": "too_many_requests", "msg": SAID}
TEXT = b"API requests too frequent: endpoint threshold=5.5"
REPLIES = [
    HttpResponse(429, TEXT, {"Retry-After": "6"}),
    HttpResponse(429, json.dumps({"detail": SAID}).encode()),
    HttpResponse(429, json.dumps(CODED).encode()),
]


@pytest.mark.parametrize("reply", REPLIES, ids=["text", "detail", "coded"])
def test_a_rate_limited_volume_create_is_not_sent_again(reply: HttpResponse) -> None:
    made = ok('{"success": true, "volume_name": "v.7"}')
    transport = ScriptedTransport([reply, made])
    with pytest.raises(AmbiguousOutcomeError) as failure:
        create_volume(scripted_client(transport), 7, 64, "attempt")
    assert failure.value.provider_failure.cause is FailureCause.RATE_LIMIT
    assert failure.value.provider_failure.rejection is RejectionCertainty.UNKNOWN
    (request,) = transport.requests
    route = (request.method, urlsplit(request.url).path)
    assert route == ("PUT", "/api/v0/volumes/")
