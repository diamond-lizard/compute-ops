#!/usr/bin/env python3
# Check that no error reply to a sent Vast create proves a rejection, with make pytest.
"""A gone offer is said to be gone; a created instance is never ruled out."""

import io
from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_transport import ScriptedTransport, refused
from fake_waiting import instant_waiting
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent_delivery_types import Status
from compute_ops.core.rent_types import Askers, RentRequest
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    RejectionCertainty,
    is_retryable,
)
from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.rental_adapter import rent_vast
from compute_ops.providers.vast.vast_errors import ApiStatusError
from compute_ops.providers.vast.vast_instances import create_instance

if TYPE_CHECKING:
    from pathlib import Path

NAMED = "no_such_ask Instance type by id 7 is not available."
CODED = b'{"error": "no_such_ask", "msg": "SECRET-WIRE-TEXT"}'
WORDED = b'{"error": "invalid_args", "msg": "no_such_ask SECRET-WIRE-TEXT"}'
GONE = [HttpResponse(s, body) for s in (404, 410) for body in (CODED, WORDED)]


@pytest.mark.parametrize(
    ("status", "code", "message", "cause", "gone"),
    [
        (401, "auth", "cannot create", FailureCause.AUTH, False),
        (402, "balance", "cannot create", FailureCause.INSUFFICIENT_FUNDS, False),
        (403, "scope", "cannot create", FailureCause.ACCESS_DENIED, False),
        (404, "no_such_ask", "cannot create", FailureCause.OTHER, True),
        (410, "no_such_ask", "cannot create", FailureCause.OTHER, True),
        (404, "invalid_args", NAMED, FailureCause.OTHER, True),
        (410, "invalid_args", NAMED, FailureCause.OTHER, True),
        (400, "invalid_args", NAMED, FailureCause.OTHER, False),
        (404, "invalid_args", "bad image", FailureCause.OTHER, False),
        (404, "wrong_route", NAMED, FailureCause.OTHER, False),
    ],
)
def test_no_error_reply_to_a_sent_create_proves_a_rejection(
    status: int, code: str, message: str, cause: FailureCause, *, gone: bool
) -> None:
    transport = ScriptedTransport([refused(status, code, message)])
    with pytest.raises(ApiStatusError) as failure:
        create_instance(scripted_client(transport), 7, {})
    facts = failure.value.provider_failure
    assert (facts.cause, facts.offer_gone) == (cause, gone)
    assert facts.rejection is RejectionCertainty.UNKNOWN
    assert not is_retryable(CallKind.CREATE, facts)
    assert len(transport.requests) == 1


@pytest.mark.parametrize("reply", GONE, ids=["404", "404-worded", "410", "410-worded"])
def test_a_gone_offer_is_unresolved_and_prints_its_wire_text_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], reply: HttpResponse
) -> None:
    rig = Rig(tmp_path)
    rig.wire.reply, rig.wire.lands = reply, False
    said = Confirmation(given_in_advance=True, input_stream=FakeTerminal())
    quiet = Terminal(unexpected_prompt, None, io.StringIO())
    request = RentRequest(ASK, instant_waiting(rig.clock), 1)
    asked = Askers(said, quiet, quiet)
    result = rent_vast(rig.wiring(), rig.access, request, asked)
    done = result.delivery
    assert done is not None
    assert done.status is Status.UNRESOLVED_INSTANCE
    assert "Vast reports the offer gone" in done.detail
    assert "has not been ruled out" in done.detail
    assert len(rig.wire.sent("PUT")) == 1
    assert "SECRET" not in f"{result.detail} {done.detail}"
    printed = capsys.readouterr()
    assert f"HTTP {reply.status}" in printed.err
    assert reply.body.decode() in printed.err
    assert "SECRET" not in printed.out
