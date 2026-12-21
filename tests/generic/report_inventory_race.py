#!/usr/bin/env python3
# Race an account-wide inventory against a writer at the real lock probe.
"""Each change commits between a completed probe and the guarded fresh read."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from typing import TYPE_CHECKING

from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.state.operation_probe import probe

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from compute_ops.core.reports.inventory_results import AccountInventory, Scope
    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.operation_probe import Liveness


def commit(barrier: Barrier, changes: Sequence[Callable[[], None]]) -> None:
    """Run each change between the reader's two meetings at the barrier."""
    for change in changes:
        barrier.wait()
        change()
        barrier.wait()


def collect_racing(
    root: Path, scopes: Sequence[Scope], *changes: Callable[[], None]
) -> AccountInventory:
    """Commit each change between a real probe and the guarded fresh read."""
    barrier = Barrier(2, timeout=10)
    pending = iter(changes)

    def pause(tree: Installation, key: str) -> Liveness:
        result = probe(tree, key)
        if next(pending, None) is not None:
            barrier.wait()
            barrier.wait()
        return result

    with ThreadPoolExecutor(1) as pool:
        reader = pool.submit(collect_inventory, root, scopes, probe_lock=pause)
        try:
            commit(barrier, changes)
            return reader.result(timeout=10)
        finally:
            barrier.abort()
