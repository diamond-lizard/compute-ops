#!/usr/bin/env python3
# Build an instance with no pin, rented or adopted, and script the world it meets.
"""Real state, slot file and writer; only the provider and endpoint are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

from checked_support import ACCOUNT, record_fingerprints
from fake_client import scripted_client
from fake_transport import ok
from host_key_fakes import Observer, Transport, Verifier
from host_key_scene import Scene, line, tick
from resource_fixtures import adopted
from retrieval_support import INSTANCE_ANSWER, Pinned, pinned
from state_fixtures import ScriptedOwner, bind

from compute_ops.core.usable_known_hosts import PinLookup
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.vast.host_key_types import HostKeyAccess

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount


def held_instance(parent: Path, *, adopt: bool) -> Pinned:
    """Instance 9 with a slot and no key: confirmed by a rental or adopted by hand."""
    if not adopt:
        return pinned(parent, "none", verify=ScriptedOwner((ACCOUNT,)))
    bound = bind(parent, ScriptedOwner((ACCOUNT,)))
    found = adopted(bound, "9", ResourceKind.INSTANCE)
    return Pinned(bound, found, PinLookup(bound.root, ACCOUNT, record_fingerprints))


def bare(
    parent: Path,
    *,
    adopt: bool = False,
    observed: tuple[bytes, ...] = (line("first"),),
    replies: tuple[str, ...] = (INSTANCE_ANSWER, INSTANCE_ANSWER),
    accounts: tuple[VerifiedAccount | None, ...] = (ACCOUNT,),
) -> Scene:
    """Script what an unpinned instance's account, endpoint and key will meet."""
    held = held_instance(parent, adopt=adopt)
    held = replace(held, lookup=replace(held.lookup, reader=record_fingerprints))
    root = held.bound.root
    transport = Transport(root, [ok(text) for text in replies])
    verifier, observer = Verifier(root, list(accounts)), Observer(root, list(observed))
    work = parent / "work"
    work.mkdir(mode=0o700)
    reader = held.lookup.reader
    access = HostKeyAccess(
        scripted_client(transport), verifier, root, tick, reader, observer, work
    )
    return Scene(held, access, transport, verifier, observer, ACCOUNT)
