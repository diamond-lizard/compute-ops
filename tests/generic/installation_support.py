#!/usr/bin/env python3
# Build disposable installations for isolation tests with make pytest.
"""Publish through the real first-use publisher; restore through the real exchange."""

from typing import TYPE_CHECKING

from publication_support import publish_copy, storage
from state_support import ACCOUNT

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_slots import slot_name
from compute_ops.core.state.publication import ensure_bound

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.transactions import Stamp
    from compute_ops.providers.base.verified_account import VerifiedAccount


def install(
    root: Path,
    account: VerifiedAccount = ACCOUNT,
    pin: bytes = b"first",
) -> Stamp:
    """Publish a bound installation by first use, then place one pin file."""
    with writer(root, create=True) as owner:
        first = ensure_bound(owner, storage(root.parent), lambda: account)
        with installation_guard(root, exclusive=owner):
            path = root / "active" / "known-hosts" / slot_name(1)
            path.touch(mode=0o600)
            path.write_bytes(pin)
    return first


def restore_copy(
    root: Path, expected: Stamp, account: VerifiedAccount = ACCOUNT
) -> Stamp:
    """Exercise actual private publication for a bound recovery copy."""
    return publish_copy(root, expected, storage(root.parent), account)
