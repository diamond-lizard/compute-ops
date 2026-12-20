#!/usr/bin/env python3
# Name the single explicit state root and the injected proof and clock for callers.
"""No default location, no discovery, and no production source of owner proof."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.bindings import VerifyOwner
    from compute_ops.core.tool_identity import ToolIdentity

type Clock = Callable[[], int]


@dataclass(frozen=True, slots=True)
class StateAccess:
    """A selected root with proof, clock and tool identity for its operations."""

    root: Path
    verify: VerifyOwner
    clock: Clock
    tool: ToolIdentity = DEFAULT_TOOL_IDENTITY
