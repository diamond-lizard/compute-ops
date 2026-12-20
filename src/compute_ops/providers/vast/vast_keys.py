"""Registering the operator's SSH public key with vast.ai, and reading it back.

Registration must happen before any instance is created: vast.ai installs the
account's keys as an instance comes up, so a key registered afterwards may not
reach an instance already running.

Registering creates something, but nothing chargeable, and registering the same
key twice is harmless --- so, unlike creating an instance or a volume, this is
simply tried again after any transient failure.
"""

from typing import TYPE_CHECKING

from compute_ops.providers.base.call_kinds import CallKind
from compute_ops.providers.vast.api_call import ApiCall
from compute_ops.providers.vast.vast_payloads import Record, record_under

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_client import VastClient

SSH_KEYS_PATH = "/api/v0/ssh/"


def register_ssh_key(client: VastClient, public_key: str) -> Record:
    """Register one SSH public key with the account, returning what was stored.

    Only the public half is ever sent. The private key named in configuration is
    read on the operator's own machine and never leaves it.
    """
    description = "register your SSH public key with vast.ai"
    call = ApiCall(
        CallKind.READ,
        "POST",
        SSH_KEYS_PATH,
        description,
        payload={"ssh_key": public_key.strip()},
    )
    return record_under(client.perform(call), "key", description)


def list_ssh_keys(client: VastClient) -> list[Record]:
    """Return the SSH public keys already registered with the account."""
    description = "list the SSH keys registered with vast.ai"
    call = ApiCall(CallKind.READ, "GET", SSH_KEYS_PATH, description)
    return [key for key in as_list(client.perform(call)) if isinstance(key, dict)]


def as_list(answer: object) -> list[object]:
    """Return the keys in an answer, whichever shape vast.ai wrapped them in.

    A bare list is documented; a record holding one under some name is what
    several neighbouring endpoints do, so both are accepted. An account with no
    keys at all is an ordinary state rather than a malformed answer.
    """
    if isinstance(answer, list):
        return answer
    if isinstance(answer, dict):
        return next(
            (value for value in answer.values() if isinstance(value, list)),
            [],
        )
    return []
