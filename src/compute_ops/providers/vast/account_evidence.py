#!/usr/bin/env python3
# Read the authenticated Vast user and that user's registered public keys.
"""Read account evidence without administering keys or asserting inventory ownership."""

from collections.abc import Mapping
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.key_registration import (
    key_material,
    registration_matches,
)
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_errors import MalformedResponseError
from compute_ops.providers.vast.vast_keys import SSH_KEYS_PATH
from compute_ops.providers.vast.vast_payloads import text_under, whole_number_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient
    from compute_ops.providers.vast.vast_payloads import Record


USER_PATH = "/api/v0/users/current/"
KEY_DESCRIPTION = "read Vast SSH key registration"


def current_user(client: VastClient) -> tuple[Record, int]:
    """Read one authenticated-user reply and the positive user ID it holds."""
    description = "read the authenticated Vast user"
    reply = client.perform(ApiCall(CallKind.READ, "GET", USER_PATH, description))
    if not isinstance(reply, Mapping):
        raise MalformedResponseError(description, "the answer was not a record")
    user_id = whole_number_under(reply, "id", description)
    if user_id <= 0:
        raise MalformedResponseError(description, "invalid user identifier")
    return reply, user_id


def current_user_id(client: VastClient) -> int:
    """Return the authenticated user ID, not proof of the inventory owner."""
    return current_user(client)[1]


def _registered_key(record: object, user_id: int) -> str:
    owner = whole_number_under(record, "user_id", KEY_DESCRIPTION)
    if owner != user_id:
        raise MalformedResponseError(KEY_DESCRIPTION, "key belongs to another user")
    try:
        return key_material(text_under(record, "key", KEY_DESCRIPTION))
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


def read_vast_keys(client: VastClient) -> tuple[str, ...]:
    """Read SSH keys scoped to the currently authenticated user."""
    return registered_keys(client, current_user_id(client))


def has_registered_key(client: VastClient, public_key: str) -> bool:
    """Read fresh registration evidence; only a valid complete list proves missing."""
    return registration_matches(public_key, partial(read_vast_keys, client))
