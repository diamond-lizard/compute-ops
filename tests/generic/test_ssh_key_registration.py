"""Tests for making sure the account has the key, however it came to have it."""

import json

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok, refused

from compute_ops.providers.vast.ssh_key_registration import ensure_ssh_key, key_body
from compute_ops.providers.vast.vast_errors import ApiStatusError

MINE = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI operator@laptop"
ADDED = '{"success": true, "key": {"id": 123}}'


def listing(*keys: str) -> str:
    """Return an answer holding the keys the account already has."""
    return json.dumps([{"id": n, "public_key": key} for n, key in enumerate(keys)])


def test_a_key_the_account_lacks_is_registered() -> None:
    transport = ScriptedTransport([ok(listing()), ok(ADDED)])
    assert ensure_ssh_key(scripted_client(transport), MINE) is True
    assert len(transport.requests) == 2


def test_a_key_the_account_already_has_is_left_alone() -> None:
    transport = ScriptedTransport([ok(listing(MINE))])
    assert ensure_ssh_key(scripted_client(transport), MINE) is False
    assert len(transport.requests) == 1


def test_the_same_key_under_a_different_comment_is_the_same_key() -> None:
    theirs = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI someone@elsewhere"
    transport = ScriptedTransport([ok(listing(theirs))])
    assert ensure_ssh_key(scripted_client(transport), MINE) is False


def test_a_key_already_there_by_the_time_we_ask_is_not_a_failure() -> None:
    already = refused(400, "invalid_args", "The SSH key already exists on this account")
    transport = ScriptedTransport([ok(listing()), already])
    assert ensure_ssh_key(scripted_client(transport), MINE) is False


def test_any_other_refusal_is_still_a_failure() -> None:
    denied = refused(403, "no_permission", "this key lacks user_write")
    transport = ScriptedTransport([ok(listing()), denied])
    with pytest.raises(ApiStatusError, match="user_write"):
        ensure_ssh_key(scripted_client(transport), MINE)


def test_keys_wrapped_in_a_record_are_read_as_readily_as_a_bare_list() -> None:
    wrapped = json.dumps({"ssh_keys": [{"id": 1, "public_key": MINE}]})
    transport = ScriptedTransport([ok(wrapped)])
    assert ensure_ssh_key(scripted_client(transport), MINE) is False


def test_a_key_is_compared_by_its_type_and_body_alone() -> None:
    assert key_body(MINE) == "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAI"
    assert key_body("") == ""
