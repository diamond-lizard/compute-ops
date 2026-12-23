#!/usr/bin/env python3
# Exercise read-only account evidence through the offline Vast transport.
"""Never confuse unavailable registration with an empty set or write a key."""

import json
from base64 import b64encode

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.vast.account_evidence import (
    current_user_id,
    has_registered_key,
)
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)


def public_key(fill: bytes) -> str:
    """Build a synthetic OpenSSH key blob, without local files or subprocesses."""
    blob = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20" + fill * 32
    return f"ssh-ed25519 {b64encode(blob).decode('ascii')}"


@pytest.mark.parametrize("value", [True, 0, -3, "42", None])
def test_user_identity_has_no_coercion_or_zero_sentinel(value: object) -> None:
    transport = ScriptedTransport([ok(json.dumps({"id": value}))])
    with pytest.raises(MalformedResponseError):
        current_user_id(scripted_client(transport))


def test_registration_is_read_only_and_rechecked_after_key_removal() -> None:
    user = ok('{"id": 42}')
    key = public_key(b"a")
    registered = ok(
        json.dumps([{"user_id": 42, "public_key": key + " provider-comment"}])
    )
    transport = ScriptedTransport([user, registered, user, ok("[]")])
    client = scripted_client(transport)
    assert has_registered_key(client, key + " local-comment")
    assert not has_registered_key(client, key)
    assert [
        (request.method, request.url.rsplit("/api/", 1)[1])
        for request in transport.requests
    ] == [
        ("GET", "v0/users/current/"),
        ("GET", "v0/ssh/"),
        ("GET", "v0/users/current/"),
        ("GET", "v0/ssh/"),
    ]


@pytest.mark.parametrize(
    "bad_row",
    [
        None,
        {"user_id": 42},
        {"user_id": "42", "public_key": public_key(b"b")},
        {"user_id": 74, "public_key": public_key(b"b")},
        {"user_id": 42, "public_key": "ssh-ed25519 !!"},
    ],
)
def test_partial_or_wrong_user_registration_cannot_confirm_a_match(
    bad_row: object,
) -> None:
    key = public_key(b"a")
    reply = [{"user_id": 42, "public_key": key}, bad_row]
    transport = ScriptedTransport([ok('{"id": 42}'), ok(json.dumps(reply))])
    with pytest.raises(MalformedResponseError):
        has_registered_key(scripted_client(transport), key)
    assert len(transport.requests) == 2


def test_denied_ssh_listing_is_not_missing_registration() -> None:
    transport = ScriptedTransport(
        [ok('{"id": 42}'), refused(403, "forbidden", "read denied")]
    )
    with pytest.raises(ApiStatusError) as problem:
        has_registered_key(scripted_client(transport), public_key(b"a"))
    assert problem.value.status == 403
