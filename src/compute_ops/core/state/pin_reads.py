#!/usr/bin/env python3
# Read a pin file and name its slot path, each inspection in its own grant.
"""No writer is involved; the reader runs while no grant is held."""

from typing import TYPE_CHECKING

from compute_ops.core.state.installation import installation
from compute_ops.core.state.pin_files import judge
from compute_ops.core.state.pin_paths import pinned_hosts
from compute_ops.core.state.pin_slots import slot_name

if TYPE_CHECKING:
    import os
    from pathlib import Path

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.pin_evidence import PinFile, PinTarget
    from compute_ops.core.state.pin_files import Reader


def _entry(tree: Installation, slot: int) -> tuple[Path, os.stat_result | None]:
    """Apply the pinned-directory and private-file rules to one slot entry."""
    name = slot_name(slot)
    with pinned_hosts(tree) as hosts:
        return hosts.path / name, hosts.lookup(name)


def _inspect(root: Path, slot: int) -> tuple[Path, os.stat_result | None]:
    """Inspect the slot entry under a short shared grant of its own."""
    with installation(root) as tree:
        return _entry(tree, slot)


def read_pin_in(root: Path, target: PinTarget, reader: Reader) -> PinFile:
    """Judge the slot file for a reader of the installation at ``root``.

    The same refusals as the writer's read apply. Each inspection takes a
    short shared grant of its own, so the reader runs with none held, never
    receives or waits for the writer lock, and a tree switched meanwhile reads
    as a changed file.
    """
    return judge(lambda: _inspect(root, target.slot), target, reader)


def slot_location(tree: Installation, slot: int) -> Path:
    """Return the absolute slot path after the same checks, absent file allowed.

    Valid only while the caller keeps the grant; never build this path elsewhere.
    """
    return _entry(tree, slot)[0]
