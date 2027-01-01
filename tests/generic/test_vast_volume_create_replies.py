#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_volume_create_replies.py
"""A volume create reply names a number only in one exact form, and leaks no text."""

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok

from compute_ops.providers.vast.http_types import HttpResponse
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_volumes import create_volume

SECRET = "SECRET-VOLUME-KEY"
ECHO = f'"msg": "{SECRET}", "key": "{SECRET}"'


def texts(error: BaseException | None) -> list[str]:
    """List every text an exception, its causes and its contexts hold."""
    if error is None:
        return []
    own = f"{error} {error!r} {error.args} {vars(error)}"
    return [own, *texts(error.__cause__), *texts(error.__context__)]


@pytest.mark.parametrize("name", ["V.0", "V.055", "V.", "v.5", "V.5 ", "V.5x", "5"])
def test_a_malformed_volume_name_names_no_volume(name: str) -> None:
    answer = f'{{"success": true, "volume_name": "{name}"}}'
    transport = ScriptedTransport([ok(answer)])
    assert create_volume(scripted_client(transport), 7, 64, "attempt") is None
    assert len(transport.requests) == 1


@pytest.mark.parametrize("name", ["null", "55", '["V.55"]'])
def test_a_volume_name_of_another_type_names_no_volume(name: str) -> None:
    transport = ScriptedTransport([ok(f'{{"success": true, "volume_name": {name}}}')])
    assert create_volume(scripted_client(transport), 7, 64, "attempt") is None


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (400, f'{{"error": "invalid_args", {ECHO}, "new_contract": 42}}'),
        (404, f'{{"error": "no_such_ask", {ECHO}}}'),
        (410, f'{{"error": "invalid_args", "msg": "no_such_ask {SECRET}"}}'),
        (429, f'{{"error": "{SECRET}", {ECHO}}}'),
        (500, f"plain text {SECRET}"),
        (200, f'{{"success": false, "error": "{SECRET}", {ECHO}}}'),
        (200, f"not JSON {SECRET}"),
        (200, f'["{SECRET}"]'),
    ],
)
def test_a_failed_volume_create_keeps_no_text_of_the_reply(
    status: int, body: str
) -> None:
    transport = ScriptedTransport([HttpResponse(status, body.encode())])
    with pytest.raises(VastApiError) as failure:
        create_volume(scripted_client(transport), 7, 64, "attempt")
    assert not any(SECRET in text for text in texts(failure.value))
    assert SECRET in (failure.value.provider_failure.shown or "")
    assert failure.value.provider_failure.candidate_id is None
    assert len(transport.requests) == 1
