#!/usr/bin/env python3
# Read the authenticated Vast user and that user's registered public keys.
"""Read account evidence without administering keys or asserting inventory ownership."""

from base64 import b64decode, b64encode
from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_keys import SSH_KEYS_PATH
from compute_ops.providers.vast.vast_payloads import text_under, whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient


USER_PATH = "/api/v0/users/current/"
KEY_DESCRIPTION = "read Vast SSH key registration"


def current_user_id(client: VastClient) -> int:
    """Return the authenticated user ID, not proof of the inventory owner."""
    description = "read the authenticated Vast user"
    reply = client.perform(ApiCall(CallKind.READ, "GET", USER_PATH, description))
    user_id = whole_number_under(reply, "id", description)
    if user_id <= 0:
        raise MalformedResponseError(description, "invalid user identifier")
    return user_id


def _key_material(text: str) -> str:
    """Compare a public key's type and encoding, never its trailing comment."""
    message = "expected an OpenSSH public key"
    try:
        name, encoded, *_ = text.split(maxsplit=2)
        kind = name.encode("ascii")
        blob = b64decode(encoded, validate=True)
    except ValueError:
        raise ValueError(message) from None
    header_end = 4 + len(kind)
    if len(blob) <= header_end or not blob.startswith(len(kind).to_bytes(4) + kind):
        raise ValueError(message)
    return f"{name} {b64encode(blob).decode('ascii')}"


def _registered_key(record: object, user_id: int) -> str:
    owner = whole_number_under(record, "user_id", KEY_DESCRIPTION)
    if owner != user_id:
        raise MalformedResponseError(KEY_DESCRIPTION, "key belongs to another user")
    try:
        return _key_material(text_under(record, "key", KEY_DESCRIPTION))
    except ValueError:
        raise MalformedResponseError(KEY_DESCRIPTION, "invalid public key") from None


def registered_keys(client: VastClient, user_id: int) -> tuple[str, ...]:
    """Return the complete key list or fail; never silently drop malformed rows."""
    reply = client.perform(
        ApiCall(CallKind.READ, "GET", SSH_KEYS_PATH, KEY_DESCRIPTION)
    )
    if not isinstance(reply, list):
        raise MalformedResponseError(KEY_DESCRIPTION, "expected an array of keys")
    return tuple(_registered_key(record, user_id) for record in reply)


def has_registered_key(client: VastClient, public_key: str) -> bool:
    """Read fresh registration evidence; only a valid complete list proves missing."""
    wanted = _key_material(public_key)
    return wanted in registered_keys(client, current_user_id(client))
