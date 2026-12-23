#!/usr/bin/env python3
# Imported by the restoration compositions, never run directly.
"""Adapt an account proof to the port which reads the incoming account."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.providers.vast.destroy_send import PROVIDER
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable

    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True)
class IncomingAccounts:
    """Answer for Vast from ``read``, which proves the account or says why not."""

    read: Callable[[], VerifiedAccount | ProviderFailure | None]

    def verify(
        self, provider: str, expected: str
    ) -> VerifiedAccount | ProviderFailure | None:
        """Report what is proven now; the expected ID is never echoed back."""
        del expected
        if provider != PROVIDER:
            return None
        try:
            return self.read()
        except VastApiError as error:
            return error.provider_failure
