#!/usr/bin/env python3
# Verify the account, the SSH key and volume ownership evidence, read-only.
"""An unverified account or key blocks new spending; no key is ever registered."""

from typing import TYPE_CHECKING

from compute_ops.core.labels import parse_label
from compute_ops.core.rental_selection_types import Refusal, refuse
from compute_ops.core.state.bindings import verify_account
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.resources import recorded
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.key_registration import (
    key_material,
    registration_matches,
)
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.base.verified_account import UNPROVEN_KEY

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount


def require_bound(db: sqlite3.Connection, proof: VerifiedAccount) -> None:
    """Refuse an account other than the one this state was bound to."""
    try:
        verify_account(db, proof)
    except StateError:
        refuse(Refusal.ACCOUNT, "the provider account differs from the bound one")


def verified_account(
    root: Path,
    check_access: Callable[[], VerifiedAccount | ProviderFailure],
    name: str,
) -> VerifiedAccount:
    """Verify the account at the provider, outside SQL, then against the binding."""
    proof = check_access()
    if isinstance(proof, ProviderFailure):
        if proof.cause is FailureCause.OWNER_PROOF_UNAVAILABLE:
            refuse(Refusal.ACCOUNT, UNPROVEN_KEY)
        text = f"account verification failed ({proof.cause.value}); check credentials"
        refuse(Refusal.ACCOUNT, text)
    if proof.provider != name:
        refuse(Refusal.ACCOUNT, "the account evidence names a different provider")
    with installation(root) as tree, snapshot(tree) as db:
        require_bound(db, proof)
    return proof


def checked_key(
    list_keys: Callable[[], Sequence[str]],
    read_key: Callable[[], str],
    accepted: str | None,
    command: str,
) -> str:
    """Return the normalized configured key once it is proven registered.

    Missing registration and an inconclusive check are separate refusals; an
    accepted key must still be the configured one. Nothing is registered.
    """
    try:
        wanted = key_material(read_key())
    except OSError, ValueError:
        refuse(Refusal.KEY_UNCHECKED, "the configured SSH public key is unreadable")
    if accepted is not None and wanted != accepted:
        refuse(Refusal.CHANGED, "the configured SSH public key changed; nothing sent")
    try:
        found = registration_matches(wanted, list_keys)
    except ProviderCallError, ValueError:
        refuse(Refusal.KEY_UNCHECKED, f"registration unverified; retry {command}")
    if not found:
        text = f"key not registered; register it with the provider, rerun {command}"
        refuse(Refusal.KEY_MISSING, text)
    return wanted


def ownership_warnings(
    db: sqlite3.Connection, ref: ResourceId, label: str | None, prefix: str
) -> tuple[str, ...]:
    """Say when a volume has no local record or was not shown to be tool-made."""
    name, found = f"volume {ref.provider}:{ref.native_id}", []
    if recorded(db, ref, ResourceKind.VOLUME) is None:
        found.append(f"{name} has no record in this state")
    if label is None or parse_label(prefix, label) is None:
        found.append(f"{name} was not shown to be created by this tool")
    return tuple(found)
