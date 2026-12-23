#!/usr/bin/env python3
# Imported by every composition which proves the account behind a Vast client.
"""Build the live account verifier and classify what asking it produced."""

from functools import partial
from typing import TYPE_CHECKING

from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.vast.account_owner import verify_personal_account
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient


def personal_account_verifier(now: Callable[[], int]) -> AccountVerifier:
    """Return the verifier of personal accounts, timed by ``now``.

    ``now`` returns integer UTC microseconds. Nothing is read until the
    verifier is called, and every call reads again.
    """
    return partial(verify_personal_account, now=now)


def checked_access(
    client: VastClient, verify: AccountVerifier
) -> VerifiedAccount | ProviderFailure:
    """Ask ``verify`` through ``client``, keeping a failed read distinct."""
    try:
        proof = verify(client)
    except VastApiError as error:
        return error.provider_failure
    if proof is None:
        return ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE)
    return proof
