#!/usr/bin/env python3
# Record a host key for a Vast instance through a narrow, read-only port.
"""The same client, account verifier and observer a replacement is given."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.host_key_record_types import HostKeyRecording, Listed
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.vast.checked_listing import fresh_listing
from compute_ops.providers.vast.host_key_evidence import observed_record

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.state.pin_files import Reader
    from compute_ops.providers.base.identity import ResourceId
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.host_key_types import HostKeyAccess, ObserveHostKey
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class VastHostKeyPort:
    """Read the instance's endpoint and the key presented there; log in to nothing."""

    client: VastClient
    observe: ObserveHostKey
    reader: Reader
    workspace: Path

    def listed(self, instance: ResourceId, proof: VerifiedAccount) -> Listed:
        """Return the endpoint and label the provider reports for the instance now."""
        return Listed(*fresh_listing(self.client, instance, proof))

    def record(self, endpoint: tuple[str, int], expected: str) -> bytes:
        """Return the one exact record the endpoint presents, proven to be expected."""
        args = (self.observe, self.reader, self.workspace, endpoint, expected)
        return observed_record(*args)


def vast_recording(
    access: HostKeyAccess, confirmation: Confirmation
) -> HostKeyRecording:
    """Build the library call's inputs from the access a replacement already uses."""
    state = StateAccess(access.root, lambda: access.verify(access.client), access.clock)
    port = VastHostKeyPort(
        access.client, access.observe, access.reader, access.workspace
    )
    return HostKeyRecording(state, port, access.reader, confirmation)
