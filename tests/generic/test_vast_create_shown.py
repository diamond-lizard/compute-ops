#!/usr/bin/env python3
# Check what a failed Vast create lets its operator see of the reply, with make pytest.
"""The whole reply rides on the failure for display only, never filtered."""

from typing import TYPE_CHECKING

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport

from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import create_instance
from compute_ops.providers.vast.vast_volumes import create_volume, create_volume_reply

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.vast.vast_client import VastClient

SECRET = "SECRET-INSTANCE-KEY"
LONG = "x" * 2000
FULL = f'"msg": "{SECRET}", "instance_api_key": "{SECRET}", "pad": "{LONG}"'
UNSUCCESSFUL = [
    (400, f"{{{FULL}}}"),
    (404, f"{{{FULL}}}"),
    (429, f"{{{FULL}}}"),
    (500, f"{{{FULL}}}"),
    (503, f"plain text {SECRET}"),
    (200, f'{{"success": false, {FULL}}}'),
    (200, f"not JSON {SECRET}"),
]
NO_ID = f'{{"success": true, "key": "{SECRET}"}}'


def instance(client: VastClient) -> object:
    return create_instance(client, 7, {})


def volume(client: VastClient) -> object:
    return create_volume(client, 7, 64, "attempt")


def shown_by(send: Callable[[VastClient], object], status: int, body: str) -> str:
    """Run one create against this reply and return the text shown for it."""
    transport = ScriptedTransport([HttpResponse(status, body.encode())])
    with pytest.raises(VastApiError) as failure:
        send(scripted_client(transport))
    assert len(transport.requests) == 1
    shown = failure.value.provider_failure.shown
    assert shown is not None
    return shown


@pytest.mark.parametrize("send", [instance, volume])
@pytest.mark.parametrize(("status", "body"), UNSUCCESSFUL)
def test_a_create_that_is_not_a_success_shows_its_status_and_whole_body(
    send: Callable[[VastClient], object], status: int, body: str
) -> None:
    shown = shown_by(send, status, body)
    assert f"HTTP {status}" in shown
    assert shown.endswith(body)


@pytest.mark.parametrize(
    "body",
    [NO_ID, f'{{"success": true, "new_contract": 0, "key": "{SECRET}"}}'],
    ids=["missing", "invalid"],
)
def test_an_instance_create_naming_no_id_shows_its_whole_body(body: str) -> None:
    shown = shown_by(instance, 200, body)
    assert "HTTP 200" in shown
    assert shown.endswith(body)


def test_a_volume_create_naming_no_id_returns_the_whole_body_to_show() -> None:
    transport = ScriptedTransport([HttpResponse(200, NO_ID.encode())])
    number, shown = create_volume_reply(scripted_client(transport), 7, 64, "attempt")
    assert number is None
    assert "HTTP 200" in shown
    assert shown.endswith(NO_ID)
