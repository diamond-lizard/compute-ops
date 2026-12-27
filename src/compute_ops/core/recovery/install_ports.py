#!/usr/bin/env python3
# Declare the caller-supplied request and ports of a restoration; never run.
"""Credentials stay behind the account port; nothing here touches a provider."""

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.recovery.install_prompts import Prompter
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.core.state.publication_context import Storage
    from compute_ops.providers.base.provider_failures import ProviderFailure
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(frozen=True, slots=True, kw_only=True)
class RestoreInput:
    """The named backup exactly as given, a scratch directory and the root."""

    root: Path
    source: Path
    scratch: Path
    storage: Storage


class AccountPort(Protocol):
    """Read the incoming account's identity with the configured credentials."""

    def verify(
        self, provider: str, expected: str
    ) -> VerifiedAccount | ProviderFailure | None:
        """Return the provider-reported account, or why it cannot be shown.

        ``None`` means no usable credentials. A raised programming error is
        never turned into unavailability.
        """
        ...


@dataclass(frozen=True, slots=True, kw_only=True)
class InstallPorts:
    """Decisions, account reads, the local pin reader and an integer clock.

    ``recheck`` raises when what the caller was shown has changed; it is called
    under the writer lock, before anything is staged.
    """

    confirm: Prompter
    accounts: AccountPort
    pins: Reader
    clock: Callable[[], int]
    recheck: Callable[[], None] | None = None
