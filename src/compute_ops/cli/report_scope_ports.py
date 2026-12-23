#!/usr/bin/env python3
# Imported to type what the report commands need to list each provider.
"""Name the port that opens inventory scopes and what it borrows."""

from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from contextlib import AbstractContextManager

    from compute_ops.cli.marketplace import Host
    from compute_ops.config.provider_reads import ProviderReads
    from compute_ops.core.reports.inventory_results import Scope
    from compute_ops.providers.vast.checked_connection import AccountVerifier


class ScopeHost(Protocol):
    """The provider services and inventory-owner proof a scope may borrow."""

    @property
    def market(self) -> Host:
        """Supply credentials and transports."""

    @property
    def verify(self) -> AccountVerifier:
        """Vouch for the account that owns an inventory."""


class ScopeOpener(Protocol):
    """Open one inventory scope per configured provider for one report."""

    def __call__(
        self, machine: ScopeHost, /, reads: ProviderReads, *, charges: bool
    ) -> AbstractContextManager[tuple[Scope, ...]]:
        """Yield the scopes and release on exit whatever opening them took."""
