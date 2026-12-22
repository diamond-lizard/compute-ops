#!/usr/bin/env python3
# Read the local trust a host-key replacement may or may not have changed.
"""Stamp, key row, pending intent and file bytes, plus exact usability of a key."""

from typing import TYPE_CHECKING

import pytest
from host_key_approval import Approval
from installation_support import restore_copy
from pin_support import slot_file
from state_support import ACCOUNT

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_reads import read_pin_in
from compute_ops.core.state.pins import HostKey, host_key, pending_pin, usable_pin
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.core.state.transactions import Stamp, stamp
from compute_ops.providers.vast.host_key_replacement import replace_host_key

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.state.pin_evidence import PendingPin
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.host_key_types import HostKeyRequest

type Frozen = tuple[Stamp, HostKey | None, PendingPin | None, bytes | None]


def frozen(this: Scene) -> Frozen:
    """Everything a refusal must leave alone, read through fresh handles."""
    slot = this.target.slot
    with installation(this.root) as tree, snapshot(tree) as db:
        state = (stamp(db), host_key(db, slot), pending_pin(db, slot))
    path = slot_file(this.root)
    return (*state, path.read_bytes() if path.exists() else None)


def trusts(this: Scene, fingerprint: str) -> bool:
    """Whether record and file both stand behind exactly this key right now."""
    want = PinFile(this.target, fingerprint)
    seen = read_pin_in(this.root, this.target, this.access.reader)
    with installation(this.root) as tree, snapshot(tree) as db:
        return seen == want and usable_pin(db, this.account, this.target, want)


def recovering(root: Path, account: VerifiedAccount = ACCOUNT) -> None:
    """Replace the installation at ``root`` by a restored copy awaiting recovery.

    ``account`` must be the one the installation is bound to.
    """
    restore_copy(root, local_evidence(root).observed, account)
    with installation(root) as tree, snapshot(tree) as db:
        assert pending_recovery(db) is not None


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
