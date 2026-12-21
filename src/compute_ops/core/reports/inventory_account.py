#!/usr/bin/env python3
# Verify a provider's account against the recorded binding before any listing.
"""A binding is compared, never created; recorded resources imply a binding."""

from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_results import Fault, Reason
from compute_ops.providers.base.provider_failures import ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from compute_ops.core.reports.inventory_types import InventorySource
    from compute_ops.providers.base.verified_account import VerifiedAccount


def proof_of(source: InventorySource) -> VerifiedAccount | Fault:
    """Ask the provider who the account is, or why that could not be shown."""
    try:
        proof = source.check_access()
    except ProviderCallError as error:
        return Fault(Reason.ACCOUNT_UNVERIFIED, error.failure.cause)
    if isinstance(proof, ProviderFailure):
        return Fault(Reason.ACCOUNT_UNVERIFIED, proof.cause)
    if proof.provider != source.name:
        return Fault(Reason.WRONG_PROVIDER)
    return proof


def checked(
    recorded_account: str | None, source: InventorySource
) -> VerifiedAccount | Fault:
    """Require the recorded account when one exists; an unbound provider passes."""
    proof = proof_of(source)
    if isinstance(proof, Fault):
        return proof
    if recorded_account is not None and recorded_account != proof.account_id:
        return Fault(Reason.ACCOUNT_MISMATCH)
    return proof
