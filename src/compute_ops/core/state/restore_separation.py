#!/usr/bin/env python3
# Check restore input paths before consent, changing nothing.
"""Read-only: no lock, probe, sync or created entry, on any root state."""

import os
from contextlib import ExitStack
from typing import TYPE_CHECKING

from compute_ops.core.state.layout import pin_layout
from compute_ops.core.state.layout_entries import entries, is_reserved
from compute_ops.core.state.managed_paths import pin_directory
from compute_ops.core.state.publication_inputs import Protection
from compute_ops.core.state.restore_witness import observe
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.installation_guard import Guard
    from compute_ops.core.state.publication_context import Storage


def _require_unreserved(target: Path, resolved: Path) -> None:
    if resolved != target and resolved.is_relative_to(target):
        first = resolved.relative_to(target).parts[0]
        if is_reserved(first):
            message = f"Protected input overlaps reserved state entry {target / first}"
            raise StateError(message)


def _absent(target: Path, storage: Storage) -> None:
    for location in storage.protected:
        try:
            resolved = location.resolve(strict=True)
        except OSError as error:
            message = f"Cannot verify protected input {location}; preserve state"
            raise StateError(message) from error
        if target == resolved or target.is_relative_to(resolved):
            message = "Protected input contains the publication root"
            raise StateError(message)


def require_separate_inputs(root: Path, storage: Storage) -> None:
    """Refuse inputs that alias, contain or sit under what restore will manage.

    Needs no guard. An input below ``root/backups`` or any other unreserved
    name is allowed; ``active``, stage, receipt, lock and legacy names are not.
    """
    target = root.resolve()
    try:
        with ExitStack() as stack:
            entries(pin_directory(stack, target))
    except FileNotFoundError:
        _absent(target, storage)
        return
    inputs = Protection.capture(target, storage.protected, storage.input_stat)
    for item in inputs.witnesses:
        _require_unreserved(target, item.resolved)


def require_separate_active(guard: Guard, storage: Storage) -> None:
    """Under the caller's guard, refuse inputs aliased into the live tree."""
    inputs = Protection.capture(guard.root, storage.protected, storage.input_stat)
    inputs.require_separate(guard.root, "active")
    for item in inputs.witnesses:
        _require_unreserved(guard.root, item.resolved)
    with ExitStack() as stack:
        _, pinned = pin_layout(stack, guard)
        if pinned is not None:
            inputs.exclude(os.fstat(pinned))
            observe(guard.root / "active", pinned, inputs.exclude)
