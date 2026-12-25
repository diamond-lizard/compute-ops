#!/usr/bin/env python3
# Check a Vast volume create is never repeated nor sent by rentals, with make pytest.
"""A 429 leaves a create unclear, and the rental adapter refuses before sending."""

import json
from dataclasses import replace
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from rental_selection_market_support import NEW, choose
from rental_selection_support import capacity, offer
from rental_selection_terms_support import FakeVolumes, held
from vast_rental_adapter_support import Owner

from compute_ops.core.rent_orders import VolumeOrder
from compute_ops.core.rental_selection_capacity import volume_terms
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.rental_adapter_runtime import Runtime
from compute_ops.providers.vast.retry_errors import AmbiguousOutcomeError
from compute_ops.providers.vast.vast_volumes import create_volume

if TYPE_CHECKING:
    from pathlib import Path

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


def test_the_rental_adapter_sends_no_volume_create(tmp_path: Path) -> None:
    transport = ScriptedTransport([])
    owner = Owner(None)
    run = Runtime(scripted_client(transport), owner, tmp_path)
    quote = volume_terms(capacity(), 128, "USD")
    sent = AttemptStatus.UNCONFIRMED
    attempt = Attempt("a1", "o1", "vast", "label_a1", sent, quote, None, None)
    plan = held(offer(), choose(FakeVolumes(), NEW))
    order = VolumeOrder(attempt, replace(plan, request=NEW, policy=NEW.policy))
    with pytest.raises(ProviderCallError) as failure:
        run.send_volume(order)
    proven = RejectionCertainty.PROVEN_REJECTED
    assert failure.value.failure == ProviderFailure(FailureCause.OTHER, proven)
    assert (transport.requests, owner.clients) == ([], [])
