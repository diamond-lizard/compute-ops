#!/usr/bin/env python3
# Imported through compute_ops.api: hold what one provider session works over.
"""Define the local state location, the owner proof and the session handle."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state_access import StateAccess
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state_access import Clock
    from compute_ops.core.tool_identity import ToolIdentity
    from compute_ops.providers.base.verified_account import VerifiedAccount
    from compute_ops.providers.vast.checked_connection import AccountVerifier
    from compute_ops.providers.vast.vast_client import VastClient

type OwnerProof = Callable[[str], VerifiedAccount | None]
"""Prove who owns the account behind the given API key, or return None.

The library cannot establish inventory ownership by itself, so the caller
supplies that evidence. It is asked with the very key the session sends, and
may be asked again while the state writer lock is held. Return None whenever
the owner cannot be established; the operation then refuses.
"""


@dataclass(frozen=True, slots=True)
class LocalState:
    """The state area to work in, its clock and the tool identity it belongs to.

    ``clock`` returns the current time in integer UTC microseconds.
    """

    root: Path
    clock: Clock
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY


@dataclass(frozen=True, slots=True)
class VastSession:
    """One open Vast session, obtained from ``compute_ops.api``.

    Treat the handle as opaque: its attributes and constructor are internal
    and may change in any release.

    ``instance_creation`` records whether instance creation has been established
    as safe to send. While it is False every rental is refused, whatever the
    owner proof says; ``open_vast_session`` leaves it False.
    """

    client: VastClient
    verify: AccountVerifier
    local: LocalState
    instance_creation: bool = False

    @property
    def state(self) -> StateAccess:
        """Return guarded state access proven through this session's client."""
        local = self.local
        return StateAccess(
            local.root, lambda: self.verify(self.client), local.clock, local.tool
        )
