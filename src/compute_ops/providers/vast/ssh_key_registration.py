"""Making sure the account has the operator's key, however it got there.

What matters before an instance is created is that the key is registered, not
that this particular run registered it. A key already on the account is
therefore success, not failure: vast.ai refuses a second registration of the
same key, and treating that refusal as a problem would stop a rental for a
reason that is not one.

The account is asked first, so the ordinary case is one read rather than a
refusal, and the refusal is still tolerated in case something registered the key
between asking and trying.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.vast.vast_errors import ApiStatusError
from compute_ops.providers.vast.vast_keys import list_ssh_keys, register_ssh_key

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient

ALREADY_EXISTS = "already exists"
KEY_FIELDS = ("public_key", "key", "ssh_key")


def ensure_ssh_key(client: VastClient, public_key: str) -> bool:
    """Make sure the account has this key, returning whether it had to be added."""
    if is_registered(client, public_key):
        return False
    return register_tolerantly(client, public_key)


def register_tolerantly(client: VastClient, public_key: str) -> bool:
    """Register a key, treating "it is already there" as the success it is."""
    try:
        register_ssh_key(client, public_key)
    except ApiStatusError as error:
        if ALREADY_EXISTS in str(error).lower():
            return False
        raise
    return True


def is_registered(client: VastClient, public_key: str) -> bool:
    """Return whether the account already holds this exact key."""
    wanted = key_body(public_key)
    return any(key_body(recorded_key(key)) == wanted for key in list_ssh_keys(client))


def recorded_key(key: object) -> str:
    """Return the key text out of one of vast.ai's own key records."""
    if not isinstance(key, dict):
        return ""
    for field in KEY_FIELDS:
        value = key.get(field)
        if isinstance(value, str) and value:
            return value
    return ""


def key_body(public_key: str) -> str:
    """Return a key's type and body, without the comment people put on the end.

    Two copies of the same key differing only in their trailing comment are the
    same key, and registering the second would be refused as a duplicate.
    """
    fields = public_key.split()
    return " ".join(fields[:2])
