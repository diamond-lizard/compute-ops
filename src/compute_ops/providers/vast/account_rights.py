#!/usr/bin/env python3
# Imported by the account owner proof: judge what the user reply says of the key.
"""Only a positive statement of the permission counts; no content is kept."""

from collections.abc import Mapping
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from compute_ops.providers.vast.vast_payloads import Record


def sees_every_instance(user: Record) -> bool:
    """Return whether the reply shows that the key sees every instance.

    That takes ``rights.api.instance_read`` as an empty object. Vast gives every
    key some basic routes, among them the instance list; they do not count,
    because such a key gets a list without an error and may still be shown less.
    """
    rights = user.get("rights")
    if not isinstance(rights, Mapping):
        return False
    api = rights.get("api")
    if not isinstance(api, Mapping):
        return False
    read = api.get("instance_read")
    return isinstance(read, Mapping) and not read
