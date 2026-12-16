#!/usr/bin/env python3
# Name the single explicit state root and the injected proof and clock for callers.
"""No default location, no discovery, and no production source of owner proof."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.bindings import VerifyOwner

type Clock = Callable[[], int]


@dataclass(frozen=True, slots=True)
class StateAccess:
    """One explicitly selected root, with the owner proof and clock supplied."""

    root: Path
    verify: VerifyOwner
    clock: Clock
