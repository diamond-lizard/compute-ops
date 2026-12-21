#!/usr/bin/env python3
# Compose a borrow-only Vast provider for configuration and account diagnostics.
"""Expose marketplace access without implying verified inventory ownership."""

from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.retry_recovery import Recovery
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.account_evidence import read_vast_keys
from compute_ops.providers.vast.marketplace import VastMarketplace
from compute_ops.providers.vast.vast_client import VastClient
from compute_ops.providers.vast.vast_errors import VastApiError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator
    from contextlib import AbstractContextManager

    from compute_ops.config.read_access import ReadAccess
    from compute_ops.providers.vast.http_transport import HttpTransport


@dataclass(frozen=True, slots=True)
class SetupServices:
    """The external dependencies required to open a checkout setup session."""

    read_key: Callable[[str], str]
    transport: Callable[[], AbstractContextManager[HttpTransport]]


class VastSetupProvider(VastMarketplace):
    """Offer authenticated reads without claiming unproved account guarantees."""

    def check_access(self) -> ProviderFailure:
        """Withhold inventory-owner proof; an authenticated user ID is not proof."""
        return ProviderFailure(FailureCause.OWNER_PROOF_UNAVAILABLE)

    def list_ssh_keys(self) -> tuple[str, ...]:
        """Check registration on the authenticated user without changing keys."""
        try:
            return read_vast_keys(self.client)
        except VastApiError as error:
            message = "Vast user SSH keys could not be read"
            raise ProviderCallError(error.provider_failure, message) from None


@contextmanager
def open_vast_setup(
    services: SetupServices, access: ReadAccess
) -> Iterator[VastSetupProvider]:
    """Read one credential and close only the transport opened for this session."""
    key = services.read_key(access.pass_entry)
    with services.transport() as transport:
        yield VastSetupProvider(VastClient(transport, key, Recovery(access.retry)))
