#!/usr/bin/env python3
# Settle or cancel an interrupted host-key replacement from local evidence only.
"""The account is proven with the same client; no endpoint or key is observed."""

from typing import TYPE_CHECKING

from vast_engine.host_key_facts import account_of
from vast_engine.state.locks import writer
from vast_engine.state.pin_resolution import pending_replacement, resolve_replacement
from vast_engine.state.schema import StateError

if TYPE_CHECKING:
    from vast_engine.host_key_types import HostKeyAccess
    from vast_engine.identity import ResourceId
    from vast_engine.state.pin_evidence import PinFile


def resolve_host_key_replacement(
    access: HostKeyAccess, instance: ResourceId
) -> PinFile:
    """Record the verified new key or keep the verified old one, never a third.

    Opens no new replacement. The slot file must hold exactly the old or the
    intended new key; anything else is refused with the pending replacement
    kept. A failure while settling or cancelling also keeps it pending, though
    a replacement sibling may already be gone; resolving can be repeated.
    """
    proof = account_of(access)
    pending = pending_replacement(access.root, proof, instance)
    if pending is None:
        message = "No interrupted host key replacement for this instance"
        raise StateError(message)
    with writer(access.root) as owner:
        return resolve_replacement(owner, proof, pending, access.reader, access.clock)
