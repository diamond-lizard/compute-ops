#!/usr/bin/env python3
# Read the provider facts a host-key replacement stands on, before and after consent.
"""Account through the same client, exact endpoint, and the key observed there."""

from typing import TYPE_CHECKING

from compute_ops.core.state.schema import StateError
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.verified_account import UNPROVEN_KEY
from compute_ops.providers.vast.checked_listing import fresh_endpoint
from compute_ops.providers.vast.host_key_evidence import observed_record

if TYPE_CHECKING:
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.host_key_types import HostKeyAccess, HostKeyRequest

CHANGED = "The {} changed since you answered; nothing was replaced"


def account_of(access: HostKeyAccess) -> VerifiedAccount:
    """Prove the account with the same client that reads the instance."""
    proof = access.verify(access.client)
    if proof is None:
        raise UnverifiedPinError(UNPROVEN_KEY)
    return proof


def facts(
    access: HostKeyAccess, request: HostKeyRequest
) -> tuple[VerifiedAccount, tuple[str, int]]:
    """Prove the account, then read the exact endpoint it reports now."""
    proof = account_of(access)
    return proof, fresh_endpoint(access.client, request.instance, proof)


def recheck(
    access: HostKeyAccess,
    request: HostKeyRequest,
    first: VerifiedAccount,
    endpoint: tuple[str, int],
    record: bytes,
) -> VerifiedAccount:
    """After the answer: the same account, endpoint and observed key, or refuse."""
    proof, again = facts(access, request)
    if (proof.provider, proof.account_id) != (first.provider, first.account_id):
        raise StateError(CHANGED.format("provider account"))
    if again != endpoint:
        raise StateError(CHANGED.format("provider endpoint"))
    seen = observed_record(
        access.observe, access.reader, access.workspace, endpoint, request.new
    )
    if seen != record:
        raise StateError(CHANGED.format("observed key"))
    return proof
