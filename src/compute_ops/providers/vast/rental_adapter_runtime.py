#!/usr/bin/env python3
# Give one borrowed Vast client its fresh account proof and its single create send.
"""One CREATE per call, no replay; wire text never leaves as an error message."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from compute_ops.core.native_ids import native_text
from compute_ops.core.rental_selection_key import verified_account
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_failures import (
    FailureCause,
    ProviderFailure,
    RejectionCertainty,
)
from compute_ops.providers.base.provider_outcomes import ProviderCallError
from compute_ops.providers.vast.account_access import checked_access
from compute_ops.providers.vast.account_evidence import read_vast_keys
from compute_ops.providers.vast.rental_adapter_requests import OrderError, instance_call
from compute_ops.providers.vast.vast_errors import VastApiError
from compute_ops.providers.vast.vast_instances import create_instance
from compute_ops.providers.vast.volume_send import send_ordered_volume

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from compute_ops.core.create_attempt_types import SendReply
    from compute_ops.core.rent_orders import InstanceOrder, VolumeOrder
    from compute_ops.core.state_access import StateAccess
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient

PROVIDER = "vast"
LOCAL = ProviderFailure(FailureCause.OTHER, RejectionCertainty.PROVEN_REJECTED)


def provider_error(error: VastApiError) -> ProviderCallError:
    """Keep the classification and drop every word the wire supplied."""
    failure = error.provider_failure
    return ProviderCallError(failure, f"the provider call failed ({failure.cause})")


@dataclass(frozen=True, slots=True)
class Runtime:
    """The client, the injected live verifier and the state root it is judged in."""

    client: VastClient
    verify: AccountVerifier
    root: Path

    def check_access(self) -> VerifiedAccount | ProviderFailure:
        """Ask the injected verifier through this very client; no default proof."""
        return checked_access(self.client, self.verify)

    def bound(self, access: StateAccess) -> StateAccess:
        """Return access whose owner proof can only come from this client."""

        def owner() -> VerifiedAccount | None:
            proof = self.check_access()
            return None if isinstance(proof, ProviderFailure) else proof

        return replace(access, verify=owner)

    def fresh(self) -> VerifiedAccount:
        """Verify now and require the installation's bound account."""
        return verified_account(self.root, self.check_access, PROVIDER)

    def list_ssh_keys(self) -> Sequence[str]:
        """Read the user's complete key list; a failure is classified only."""
        try:
            return read_vast_keys(self.client)
        except VastApiError as error:
            raise provider_error(error) from None

    def send_instance(self, order: InstanceOrder) -> ResourceId:
        """Send the one instance create; the reply's own number is the ID."""
        try:
            call = instance_call(order)
        except OrderError:
            message = "the instance order differs from the accepted terms"
            raise ProviderCallError(LOCAL, message) from None
        try:
            made = create_instance(self.client, call.offer_id, call.shape)
        except VastApiError as error:
            raise provider_error(error) from None
        return ResourceId(PROVIDER, native_text(made))

    def send_volume(self, order: VolumeOrder) -> SendReply:
        """Send the one volume create; the ID the reply names is not yet proven."""
        try:
            return send_ordered_volume(self.client, order)
        except OrderError:
            message = "the volume order differs from the accepted terms"
            raise ProviderCallError(LOCAL, message) from None
        except VastApiError as error:
            raise provider_error(error) from None
