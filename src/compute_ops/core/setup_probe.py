#!/usr/bin/env python3
# Evaluate three independent operations against one read-only provider session.
"""A reachable marketplace or registered key does not prove inventory ownership."""

from typing import TYPE_CHECKING, Protocol

from compute_ops.core.check_results import failed, not_attempted, passed
from compute_ops.core.registration_advice import unverified
from compute_ops.core.search import InstanceQuery, search_instances
from compute_ops.providers.base.key_registration import registration_matches
from compute_ops.providers.base.marketplace import Marketplace
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.provider_filters import Requirement
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.base.verified_account import UNPROVEN_KEY, VerifiedAccount

if TYPE_CHECKING:
    from collections.abc import Sequence

    from compute_ops.core.check_results import CheckResult
    from compute_ops.providers.base.provider_failures import ProviderFailure


class SetupProvider(Marketplace, Protocol):
    """Observe an account and its registered keys without administering either."""

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Return verified inventory ownership or failure evidence."""
        ...

    def list_ssh_keys(self) -> Sequence[str]:
        """Read the authenticated account's complete key list or fail."""
        ...


_PROBE = InstanceQuery(Requirement(gpu_count=1, vram_per_gpu_gb=0.1, disk_gb=10))


def held_checks(
    name: str, reason: str, *, access_failed: bool = False
) -> list[CheckResult]:
    """Report why no provider check could run without losing that provider's scope."""
    access = failed if access_failed else not_attempted
    checks = ("account owner", "instance search", "SSH key registration")
    held = (not_attempted(f"{name} {check}", reason) for check in checks)
    return [access(f"{name} credentials", reason), *held]


def _owner(provider: SetupProvider) -> CheckResult:
    name = f"{provider.name} account owner"
    evidence = provider.check_access()
    if isinstance(evidence, VerifiedAccount):
        if evidence.provider == provider.name:
            return passed(name, "inventory owner verified")
        reason = "owner evidence names a different provider"
    elif evidence.cause is FailureCause.OWNER_PROOF_UNAVAILABLE:
        reason = UNPROVEN_KEY
    else:
        reason = f"owner verification failed: {evidence.cause.value}"
    return failed(name, reason)


def _search(provider: SetupProvider) -> CheckResult:
    name = f"{provider.name} instance search"
    try:
        offers = search_instances(provider, _PROBE)
    except ProviderCallError:
        return failed(name, "a read-only instance search failed")
    return passed(name, f"read-only instance search returned {len(offers)} offers")


def _registration(
    provider: SetupProvider, key: str | None, command: str
) -> CheckResult:
    name = f"{provider.name} SSH key registration"
    if key is None:
        return not_attempted(name, "no readable configured SSH public key")
    try:
        found = registration_matches(key, provider.list_ssh_keys)
    except (ProviderCallError, ValueError) as error:
        return failed(name, unverified(error, command))
    if not found:
        return failed(
            name,
            f"key not registered; register it with {provider.name} and rerun {command}",
        )
    return passed(name, "the configured key is registered on the authenticated account")


def probe_provider(
    provider: SetupProvider, key: str | None, command: str
) -> list[CheckResult]:
    """Report independent ownership, marketplace and account registration checks."""
    return [
        passed(f"{provider.name} credentials", "credential was read"),
        _owner(provider),
        _search(provider),
        _registration(provider, key, command),
    ]
