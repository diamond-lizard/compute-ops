#!/usr/bin/env python3
# Check what the real verifier takes a user reply to show about the API key.
"""Only the permission to read every instance, stated without limits, counts."""

from urllib.parse import urlsplit

import pytest
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from ownership_wire import KEYS, NO_RIGHTS, USERS, Owned, verifier

UNLIMITED: dict[str, object] = {}
NOT_SHOWN: dict[str, object] = {
    "no-instance-read": {"api": {}},
    "only-basic-routes": {"api": {"user_read": {}, "misc": {}}},
    "narrowed": {"api": {"instance_read": {"api.id": {"eq": 5}}}},
    "null": {"api": {"instance_read": None}},
    "list": {"api": {"instance_read": []}},
    "string": {"api": {"instance_read": ""}},
    "no-rights": NO_RIGHTS,
    "null-rights": None,
    "string-rights": "all",
    "no-api": {},
    "null-api": {"api": None},
    "list-api": {"api": ["instance_read"]},
}


def shown(rights: object) -> bool:
    """Verify a key with these rights, which takes the two ownership reads only."""
    wire = Owned(ScriptedTransport([]), rights=rights)
    proof = verifier()(scripted_client(wire))
    assert proof is not None
    assert [urlsplit(sent.url).path for sent in wire.requests] == [USERS, KEYS]
    return proof.sees_every_instance


def test_an_unlimited_instance_read_shows_that_every_instance_is_seen() -> None:
    assert shown({"api": {"instance_read": UNLIMITED}})


@pytest.mark.parametrize("rights", NOT_SHOWN.values(), ids=NOT_SHOWN)
def test_anything_else_does_not_show_it(rights: object) -> None:
    assert not shown(rights)
