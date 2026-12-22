#!/usr/bin/env python3
# Compose the neutral adoption entry over one read-only Vast client.
"""The verifier is given that same client, so account and target share a source."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.adoption_types import Adoption
from compute_ops.core.state_access import StateAccess
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.vast.adoption_port import VastAdoptionPort

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.confirmation import Confirmation
    from compute_ops.core.state_access import Clock
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient


@dataclass(frozen=True, slots=True)
class VastAdoptionAccess:
    """The client, its own account verifier, the state root and the clock."""

    client: VastClient
    verify: AccountVerifier
    root: Path
    clock: Clock
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY


def vast_adoption(access: VastAdoptionAccess, confirmation: Confirmation) -> Adoption:
    """Build the library call's inputs; nothing here can change the provider."""
    state = StateAccess(
        access.root, lambda: access.verify(access.client), access.clock, access.tool
    )
    return Adoption(state, VastAdoptionPort(access.client), confirmation)
