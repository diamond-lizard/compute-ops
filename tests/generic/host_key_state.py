#!/usr/bin/env python3
# Read the local trust a host-key replacement may or may not have changed.
"""Stamp, key row, pending intent and file bytes, plus exact usability of a key."""

from typing import TYPE_CHECKING

import pytest
from host_key_approval import Approval
from installation_support import restore_copy
from pin_support import slot_file

from vast_engine.host_key_replacement import replace_host_key
from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.pin_evidence import PinFile
from vast_engine.state.pin_reads import read_pin_in
from vast_engine.state.pins import HostKey, host_key, pending_pin, usable_pin
from vast_engine.state.schema import StateError
from vast_engine.state.snapshots import local_evidence
from vast_engine.state.transactions import Stamp, stamp

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene

    from vast_engine.confirmation import Confirmation
    from vast_engine.host_key_types import HostKeyRequest
    from vast_engine.state.pin_evidence import PendingPin

type Frozen = tuple[Stamp, HostKey | None, PendingPin | None, bytes]


def frozen(this: Scene) -> Frozen:
    """Everything a refusal must leave alone, read through fresh handles."""
    slot = this.target.slot
    with installation(this.root) as tree, snapshot(tree) as db:
        state = (stamp(db), host_key(db, slot), pending_pin(db, slot))
    return (*state, slot_file(this.root).read_bytes())


def trusts(this: Scene, fingerprint: str) -> bool:
    """Whether record and file both stand behind exactly this key right now."""
    want = PinFile(this.target, fingerprint)
    seen = read_pin_in(this.root, this.target, this.access.reader)
    with installation(this.root) as tree, snapshot(tree) as db:
        return seen == want and usable_pin(db, this.account, this.target, want)


def recovering(root: Path) -> None:
    """Replace the installation at ``root`` by a restored copy awaiting recovery."""
    restore_copy(root, local_evidence(root).observed)


def refused(
    this: Scene,
    request: HostKeyRequest | None = None,
    confirmation: Confirmation | None = None,
    error: type[Exception] = StateError,
    match: str | None = None,
) -> None:
    """Run the replacement, expect this refusal and prove nothing was changed."""
    before = frozen(this)
    asked = Approval().confirmation() if confirmation is None else confirmation
    with pytest.raises(error, match=match):
        replace_host_key(this.access, request or this.request(), asked)
    assert frozen(this) == before
