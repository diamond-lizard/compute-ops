#!/usr/bin/env python3
# Dispose of an instance's local pin file, before and after anything else on it.
"""Volumes have no pin; for an instance the disposal is safe to repeat."""

from typing import TYPE_CHECKING

from vast_engine.identity import ResourceKind
from vast_engine.state.pin_disposal import dispose

if TYPE_CHECKING:
    from vast_engine.identity import ResourceId
    from vast_engine.state.bindings import VerifiedAccount
    from vast_engine.state.locks import WriterLock


def dispose_pin(
    owner: WriterLock,
    proof: VerifiedAccount,
    identity: ResourceId,
    kind: ResourceKind,
    at: int,
) -> None:
    """Finish any pending pin disposal of an instance; do nothing otherwise.

    Run first, so a disposal interrupted by an earlier run is finished before
    anything new is decided about the instance, and again once a destruction
    has been settled. It opens its own installation grants, so the caller must
    not hold one. While a restoration recovery is pending the disposal is
    audited at the given time, so recovery can still be completed.
    """
    if kind is not ResourceKind.INSTANCE:
        return
    dispose(owner, proof, identity, at)
