#!/usr/bin/env python3
# Verify each incoming account through the port; never builds a proof itself.
"""A reading of the provider, compared by actual IDs and never by time."""

from typing import TYPE_CHECKING

from compute_ops.core.recovery.install_results import (
    IncomingMismatch,
    IncomingUnverified,
)
from compute_ops.core.recovery.install_stop import StoppedError
from compute_ops.providers.base.provider_failures import ProviderFailure
from compute_ops.providers.base.verified_account import VerifiedAccount

if TYPE_CHECKING:
    from compute_ops.core.recovery.install_kinds import Phase
    from compute_ops.core.recovery.install_ports import InstallPorts
    from compute_ops.core.recovery.preflight_compare_types import AccountTransition


def _accept(
    found: VerifiedAccount | ProviderFailure | None,
    change: AccountTransition,
    phase: Phase,
) -> VerifiedAccount:
    if isinstance(found, VerifiedAccount):
        if (found.provider, found.account_id) == (change.provider, change.incoming):
            return found
        raise StoppedError(
            IncomingMismatch(
                provider=change.provider,
                expected=change.incoming,
                found=found.account_id,
                phase=phase,
            )
        )
    cause = found.cause if isinstance(found, ProviderFailure) else None
    raise StoppedError(
        IncomingUnverified(provider=change.provider, cause=cause, phase=phase)
    )


def verify_incoming(
    ports: InstallPorts, changes: tuple[AccountTransition, ...], phase: Phase
) -> tuple[VerifiedAccount, ...]:
    """Read each known transition's incoming account once, in order."""
    return tuple(
        _accept(ports.accounts.verify(change.provider, change.incoming), change, phase)
        for change in changes
    )
