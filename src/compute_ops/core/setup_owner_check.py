#!/usr/bin/env python3
# Imported by setup_probe: judge one provider's account owner evidence.
"""A proven owner is not enough while its key would have every rental refused."""

from typing import TYPE_CHECKING

from compute_ops.core.check_results import failed, passed
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.verified_account import UNPROVEN_KEY, VerifiedAccount

if TYPE_CHECKING:
    from compute_ops.core.check_results import CheckResult
    from compute_ops.providers.base.provider_failures import ProviderFailure

UNSEEN_KEY = (
    "renting is refused with this API key: it was not shown to see every instance; "
    "use a key with unrestricted permission to view instances"
)


def owner_check(
    provider: str, evidence: VerifiedAccount | ProviderFailure
) -> CheckResult:
    """Pass only for this provider's proven owner with a key that may rent."""
    name = f"{provider} account owner"
    if isinstance(evidence, VerifiedAccount):
        if evidence.provider != provider:
            reason = "owner evidence names a different provider"
        elif not evidence.sees_every_instance:
            reason = UNSEEN_KEY
        else:
            return passed(name, "inventory owner verified")
    elif evidence.cause is FailureCause.OWNER_PROOF_UNAVAILABLE:
        reason = UNPROVEN_KEY
    else:
        reason = f"owner verification failed: {evidence.cause.value}"
    return failed(name, reason)
