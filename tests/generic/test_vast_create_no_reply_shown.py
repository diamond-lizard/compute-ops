#!/usr/bin/env python3
# Check a Vast create that got no reply shows the exception, with make pytest.
"""The type and the text of the exception are shown, and only shown."""

from typing import TYPE_CHECKING

import httpx
import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from compute_ops.providers.vast.http_types import HttpRequest, NetworkFailureError
from compute_ops.providers.vast.httpx_transport import open_transport
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import create_instance
from compute_ops.providers.vast.vast_volumes import create_volume

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.vast.vast_client import VastClient

WORDS = "SECRET-WORDS-OF-THE-EXCEPTION"
LOST = NetworkFailureError("PUT", "https://vast.test/", "ReadTimeout", WORDS)


def instance(client: VastClient) -> object:
    return create_instance(client, 7, {})


def volume(client: VastClient) -> object:
    return create_volume(client, 7, 64, "attempt")


@pytest.mark.parametrize("send", [instance, volume])
def test_a_create_without_a_reply_shows_the_exception_type_and_text(
    send: Callable[[VastClient], object],
) -> None:
    transport = ScriptedTransport([LOST])
    with pytest.raises(VastApiError) as failure:
        send(scripted_client(transport))
    shown = failure.value.provider_failure.shown
    assert shown is not None
    assert "no complete reply" in shown
    assert f"ReadTimeout: {WORDS}" in shown
    assert WORDS not in f"{failure.value} {failure.value!r} {failure.value.args}"
    assert len(transport.requests) == 1


def test_the_real_transport_keeps_the_exceptions_type_and_text() -> None:
    def refuse(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout(WORDS)

    sending = open_transport(httpx.MockTransport(refuse))
    with sending as transport, pytest.raises(NetworkFailureError) as failure:
        transport.send(HttpRequest("PUT", "https://vast.test/"))
    assert (failure.value.reason, failure.value.text) == ("ReadTimeout", WORDS)
    assert WORDS not in str(failure.value)
