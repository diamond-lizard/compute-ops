#!/usr/bin/env python3
# Check that a rate-limited Vast create is never sent again, with make pytest.
"""A 429 does not prove that nothing was created, so only its label is looked up."""

import io
import json
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import instant_waiting
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent_delivery_types import Status as Delivered
from compute_ops.core.rent_types import Askers, RentRequest
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.rental_adapter import rent_vast

if TYPE_CHECKING:
    from pathlib import Path

SAID = "API requests too frequent endpoint threshold=4.5"
CODED = {"success": False, "error": "too_many_requests", "msg": SAID}
TEXT = b"API requests too frequent: endpoint threshold=4.5"
REPLIES = [
    HttpResponse(429, TEXT, {"Retry-After": "5"}),
    HttpResponse(429, json.dumps({"detail": SAID}).encode()),
    HttpResponse(429, json.dumps(CODED).encode()),
]
BODIES = pytest.mark.parametrize("reply", REPLIES, ids=["text", "detail", "coded"])


@BODIES
def test_a_rate_limited_create_that_landed_is_adopted_by_its_label(
    tmp_path: Path, reply: HttpResponse
) -> None:
    rig = Rig(tmp_path)
    rig.wire.reply = reply
    done = rig.rent().delivery
    (create,) = rig.wire.sent("PUT")
    label = json.loads(create.body or b"{}")["label"]
    assert done is not None
    assert done.status is Delivered.READY
    assert done.instance is not None
    exact = Target(ResourceId("vast", str(NEW)), ResourceKind.INSTANCE, label)
    assert done.instance.target == exact


@BODIES
def test_a_rate_limited_create_that_is_not_found_stays_unresolved(
    tmp_path: Path, reply: HttpResponse
) -> None:
    assert ASK.policy.create_limit > 1
    rig = Rig(tmp_path)
    rig.wire.reply, rig.wire.lands = reply, False
    said = Confirmation(given_in_advance=True, input_stream=FakeTerminal())
    quiet = Terminal(unexpected_prompt, None, io.StringIO())
    request = RentRequest(ASK, instant_waiting(rig.clock), 1)
    asked = Askers(said, quiet, quiet)
    done = rent_vast(rig.wiring(), rig.access, request, asked).delivery
    (create,) = rig.wire.sent("PUT")
    assert done is not None
    assert done.status is Delivered.UNRESOLVED_INSTANCE
    paths = [urlsplit(request.url).path for request in rig.wire.requests]
    at = rig.wire.requests.index(create)
    assert "/api/v0/bundles/" in paths[:at]
    assert "/api/v1/instances/" in paths[at + 1 :]
    assert "/api/v0/bundles/" not in paths[at + 1 :]
