#!/usr/bin/env python3
# Supply neutral account examples to a fake or the real scripted Vast reader.
"""Separate authentication, registration and failure from provider wire format."""

import json
from base64 import b64encode
from enum import StrEnum

from fake_accounts import FakeAccounts, KeyRecord
from fake_transport import ScriptedTransport, ok, refused


class Registration(StrEnum):
    """Independent observations an account directory can expose."""

    PRESENT = "present"
    MISSING = "missing"
    DENIED = "denied"
    WRONG_USER = "wrong-user"
    MALFORMED = "malformed"


TOKENS = ("test-read-only-old", "test-read-only-rotated", "test-read-only-new-user")
USERS = ("team_east:operator", "team_east:operator", "team_west:operator")
VAST_USERS = (42, 42, 63)
PUBLIC = "ssh-ed25519 " + b64encode(
    b"\0\0\0\x0bssh-ed25519\0\0\0\x20" + b"a" * 32
).decode("ascii")


def fake_accounts(mode: Registration) -> FakeAccounts:
    """Keep the same user and key directory across rotated credentials."""
    subjects = dict(zip(TOKENS, USERS, strict=True))
    valid: tuple[KeyRecord, ...] = (KeyRecord(USERS[0], PUBLIC + " in-directory"),)
    if mode is Registration.DENIED:
        return FakeAccounts(subjects, {})
    if mode is Registration.MISSING:
        return FakeAccounts(subjects, {USERS[0]: ()})
    if mode is Registration.WRONG_USER:
        valid += (KeyRecord(USERS[-1], PUBLIC),)
    if mode is Registration.MALFORMED:
        valid += (KeyRecord(USERS[0], None),)
    return FakeAccounts(subjects, {USERS[0]: valid})


def user_response(index: int) -> ScriptedTransport:
    """Return one authenticated user without attesting inventory ownership."""
    return ScriptedTransport([ok(json.dumps({"id": VAST_USERS[index]}))])


def registration_responses(mode: Registration, token: str) -> ScriptedTransport:
    """Render two reads, including a bad row after an apparent match."""
    user = ok(json.dumps({"id": VAST_USERS[0]}))
    if mode is Registration.DENIED:
        return ScriptedTransport([user, refused(403, "scope", f"key {token} refused")])
    rows: list[dict[str, object]] = []
    if mode is not Registration.MISSING:
        rows.append({"user_id": VAST_USERS[0], "public_key": PUBLIC + " in-directory"})
    if mode is Registration.WRONG_USER:
        rows.append({"user_id": VAST_USERS[-1], "public_key": PUBLIC})
    if mode is Registration.MALFORMED:
        rows.append({"user_id": VAST_USERS[0], "public_key": None})
    return ScriptedTransport([user, ok(json.dumps(rows))])
