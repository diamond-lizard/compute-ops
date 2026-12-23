#!/usr/bin/env python3
# Imported by operations which must refuse a foreign account before reading it.
"""Compare a proof with the recorded binding from a local snapshot only."""

from typing import TYPE_CHECKING

from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount


def require_bound_account(root: Path, proof: VerifiedAccount) -> None:
    """Refuse an account other than the one the state at ``root`` is bound to."""
    with installation(root) as tree, snapshot(tree) as db:
        verify_account(db, proof)
