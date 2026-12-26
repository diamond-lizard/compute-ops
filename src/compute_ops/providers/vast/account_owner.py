#!/usr/bin/env python3
# Imported where a Vast account owner proof is composed; it sends two GETs only.
"""Prove that the API key in use belongs to one personal Vast account.

Only replies which positively establish this yield an account. Rows of the key
listing may carry key material, so none of their content is kept or quoted, and
a refusal of that listing is reported by its status alone.
"""

from collections.abc import Mapping
from typing import TYPE_CHECKING, Final

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.account_evidence import current_user
from compute_ops.providers.vast.account_rights import sees_every_instance
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_errors import (
    ApiStatusError,
    MalformedResponseError,
)
from compute_ops.providers.vast.vast_payloads import field_under

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER: Final = "vast"
KEYS_PATH = "/api/v0/auth/apikeys/"
DESCRIPTION = "read the Vast API key records"


def _integer(value: object) -> bool:
    """Accept a JSON integer only; a boolean is not an identifier."""
    return type(value) is int


def _listing(client: VastClient) -> object:
    """Read the key listing; a refusal keeps nothing the server wrote."""
    try:
        return client.perform(ApiCall(CallKind.READ, "GET", KEYS_PATH, DESCRIPTION))
    except ApiStatusError as refusal:
        status = refusal.status
    # Raised after the handler so that no context holds the original refusal.
    raise ApiStatusError(DESCRIPTION, status, None, "")


def _key_rows(client: VastClient) -> list[object]:
    """Read the API key listing, or fail when the answer holds no array."""
    rows = field_under(_listing(client), "apikeys", DESCRIPTION)
    if not isinstance(rows, list):
        raise MalformedResponseError(DESCRIPTION, "'apikeys' is not an array")
    return rows


def _personal_key(rows: list[object], key_id: object, account_id: int) -> bool:
    """Judge whether exactly the used key is the account's own, outside any team."""
    records = [
        row for row in rows if isinstance(row, Mapping) and _integer(row.get("id"))
    ]
    if len(records) != len(rows):
        return False
    named = [row for row in records if row["id"] == key_id]
    if len(named) != 1:
        return False
    (row,) = named
    owner = row.get("user_id")
    if not _integer(owner) or owner != account_id:
        return False
    return "team_id" in row and row["team_id"] is None


def verify_personal_account(
    client: VastClient, now: Callable[[], int]
) -> VerifiedAccount | None:
    """Return the personal account owning ``client``'s key, or None if unproven.

    The user reply also says whether the key is shown to see every instance.
    ``now`` returns integer UTC microseconds and is read after both replies.
    Both reads happen on every call. Transport, HTTP and unreadable-answer
    failures raise ``VastApiError``.
    """
    user, account_id = current_user(client)
    key_id = user.get("key_id")
    if not _integer(key_id):
        return None
    if not _personal_key(_key_rows(client), key_id, account_id):
        return None
    sighted = sees_every_instance(user)
    return VerifiedAccount(PROVIDER, str(account_id), now(), sighted)
