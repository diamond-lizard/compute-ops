#!/usr/bin/env python3
# Inspect one state root before first use or guarded installation access.
"""Classify namespace evidence independently of live database validation."""

from contextlib import ExitStack
from dataclasses import dataclass
from enum import Enum, auto
from typing import TYPE_CHECKING

from compute_ops.core.state.layout_entries import RECEIPT, STAGE, entries
from compute_ops.core.state.layout_files import read_marker, read_receipt
from compute_ops.core.state.managed_paths import pin_directory
from compute_ops.core.state.publication_receipt import Stable, Switch, identity
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.installation_guard import Guard


class Status(Enum):
    """Only an absent namespace can be a first-use candidate."""

    ABSENT = auto()
    MANAGED = auto()
    LOST = auto()
    INTERRUPTED = auto()


@dataclass(frozen=True, slots=True)
class Layout:
    """Return the independent evidence needed for restart, never a staging grant."""

    receipt: Stable | Switch | None
    active: str | None
    stage: str | None

    @property
    def status(self) -> Status:
        """Preserve prior loss even if the namespace is empty."""
        if isinstance(self.receipt, Switch) or self.stage is not None:
            return Status.INTERRUPTED
        if self.receipt is None:
            return Status.ABSENT
        return Status.LOST if self.active is None else Status.MANAGED

    def require_active(self, root: Path, directory: int | None) -> tuple[int, str]:
        """Refuse normal access until the root and active identities agree."""
        if self.status is Status.INTERRUPTED:
            message = f"Interrupted publication at {root}; inspect before proceeding"
            raise StateError(message)
        if self.active is None or directory is None:
            message = f"Missing active installation at {root}; check path or restore"
            raise StateError(message)
        return directory, self.active


def inspect_layout(guard: Guard) -> Layout:
    """Classify root metadata under the caller's shared or exclusive guard."""
    with ExitStack() as stack:
        layout, _ = pin_layout(stack, guard)
        return layout


def pin_layout(stack: ExitStack, guard: Guard) -> tuple[Layout, int | None]:
    """Keep the inspected active directory pinned for the grant lifetime."""
    root, directory = guard.root, guard.directory()
    found = entries(directory)
    found.require_coordination(directory)
    receipt = read_receipt(root, directory) if RECEIPT in found.names else None
    active = None
    pinned = None
    if "active" in found.names:
        path = root / "active"
        pinned = pin_directory(stack, path, directory)
        active = read_marker(path, pinned)
        _check_active(root, active, receipt)
    stage = _stage(root, directory, found.stages)
    return Layout(receipt, active, stage), pinned


def _check_active(root: Path, active: str, receipt: Stable | Switch | None) -> None:
    if receipt is None or (isinstance(receipt, Stable) and receipt.current != active):
        message = f"Missing or mismatched publication receipt at {root}; inspect state"
        raise StateError(message)


def _stage(root: Path, directory: int, names: tuple[str, ...]) -> str | None:
    if not names:
        return None
    if len(names) != 1:
        message = f"Ambiguous installation stages at {root}; inspect state"
        raise StateError(message)
    (name,) = names
    token = identity(name.removeprefix(STAGE))
    with ExitStack() as stack:
        pin_directory(stack, root / name, directory)
    return token
