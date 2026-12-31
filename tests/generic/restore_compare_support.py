#!/usr/bin/env python3
# Build unresolved attempts and creates for restore comparison tests; pure values.
"""Distinct valid attempt IDs, both quote kinds and both volume-link shapes."""

from typing import TYPE_CHECKING, Final

from attempt_support import INSTANCE

from compute_ops.core.recovery.preflight_types import (
    CreateExposure,
    VolumeAttachment,
    VolumeLink,
)
from compute_ops.core.state.attempts import Attempt, AttemptStatus
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from compute_ops.core.state.terms import Quote

PROVIDER: Final = "vast"
OLD: Final = "acct-old"
NEW: Final = "acct-new"
BOUND_ACCOUNTS: Final = ((PROVIDER, OLD),)


def attempt_id(n: int) -> str:
    """Return a distinct valid local attempt ID.

    Both ends carry n: the start keeps the IDs ordered, and a resource name
    uses the end.
    """
    return f"{n:012x}4{0:03x}8{0:07x}{n:08x}"


def attempt(
    n: int,
    quote: Quote = INSTANCE,
    status: AttemptStatus = AttemptStatus.UNCONFIRMED,
    candidate_id: str | None = None,
) -> Attempt:
    """Build an unresolved attempt whose label embeds its own local ID."""
    ident = attempt_id(n)
    label = f"ops_{ident}"
    return Attempt(ident, f"op{n}", PROVIDER, label, status, quote, candidate_id, None)


def create(
    n: int,
    quote: Quote = INSTANCE,
    status: AttemptStatus = AttemptStatus.UNCONFIRMED,
    account: str = OLD,
    volume: VolumeLink | None = None,
) -> CreateExposure:
    """Build one unresolved create exposure for an account."""
    made = attempt(n, quote, status)
    return CreateExposure(account=account, attempt=made, volume=volume)


def fresh(n: int, quote: Quote) -> VolumeLink:
    """Link an instance create to its own fresh volume attempt."""
    return VolumeLink(mode=VolumeAttachment.FRESH, volume=None, fresh=attempt(n, quote))


def existing(native_id: str) -> VolumeLink:
    """Link an instance create to an existing volume by its native ID."""
    link = ResourceId(PROVIDER, native_id)
    return VolumeLink(mode=VolumeAttachment.EXISTING, volume=link, fresh=None)
