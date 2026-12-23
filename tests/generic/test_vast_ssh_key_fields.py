#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_vast_ssh_key_fields.py
"""A live row's public_key, or else its key, is what registers a key."""

import json
from base64 import b64encode

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport, ok
from setup_config_support import PUBLIC

from compute_ops.providers.vast.account_evidence import has_registered_key
from compute_ops.providers.vast.vast_errors import MalformedResponseError

OTHER = "ssh-ed25519 " + b64encode(b"\0\0\0\x0bssh-ed25519" + bytes(36)).decode()
DELETED: dict[str, object] = {"public_key": PUBLIC, "deleted_at": 1.5}


def listed(*rows: dict[str, object]) -> bool:
    reply = ok(json.dumps([{"user_id": 42, **row} for row in rows]))
    transport = ScriptedTransport([ok('{"id": 42}'), reply])
    return has_registered_key(scripted_client(transport), PUBLIC)


def test_the_documented_field_alone_is_accepted() -> None:
    assert listed({"key": PUBLIC})


@pytest.mark.parametrize(
    "unusable",
    [None, 7, "ssh-ed25519 !!"],
    ids=["null", "not-text", "malformed"],
)
def test_an_unusable_public_key_is_not_replaced_by_a_matching_key(
    unusable: object,
) -> None:
    with pytest.raises(MalformedResponseError):
        listed({"public_key": unusable, "key": PUBLIC})


def test_a_deleted_row_does_not_register_its_key() -> None:
    assert not listed(DELETED)


def test_a_live_row_registers_a_key_that_was_also_deleted_once() -> None:
    assert listed(DELETED, {"public_key": PUBLIC, "deleted_at": None})


def test_a_deleted_row_is_still_validated() -> None:
    with pytest.raises(MalformedResponseError):
        listed({"public_key": PUBLIC}, {**DELETED, "public_key": "ssh-ed25519 !!"})


def test_public_key_wins_over_a_different_matching_key() -> None:
    assert not listed({"public_key": OTHER, "key": PUBLIC})
