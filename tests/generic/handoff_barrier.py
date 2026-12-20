#!/usr/bin/env python3
# Pause handoff at the commit boundary.
"""Run pause callbacks immediately before or after a real commit."""

from contextlib import contextmanager
from typing import TYPE_CHECKING

from compute_ops.core.state.operation_write import Decision, write

if TYPE_CHECKING:
    import sqlite3
    from collections.abc import Callable, Iterator

    from compute_ops.core.state.installation import Installation
    from compute_ops.core.state.recovery_progress import Resolution


@contextmanager
def boundary(
    tree: Installation,
    choice: Decision,
    audit: Resolution | None,
    *,
    pause: Callable[[], None],
    after: bool,
) -> Iterator[sqlite3.Connection]:
    """Stop immediately before or after real commit while still under the guard."""
    with write(tree, choice, audit) as db:
        yield db
        if not after:
            pause()
    if after:
        pause()
