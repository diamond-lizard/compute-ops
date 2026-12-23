#!/usr/bin/env python3
# Imported by compute_ops.cli.action_binding before it asks or creates anything.
"""Tell absent state apart from existing, lost and interrupted state."""

from typing import TYPE_CHECKING

from compute_ops.core.state.installation_guard import installation_guard
from compute_ops.core.state.installation_probe import has_guard
from compute_ops.core.state.layout import Status
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import existing_root
from compute_ops.core.state.tree_access import classify

if TYPE_CHECKING:
    from pathlib import Path


def never_published(root: Path) -> bool:
    """Tell whether no state was ever published at ``root``; create nothing.

    Lost and interrupted state is not absence: the operation's own guards
    refuse it.
    """
    try:
        path = existing_root(root)
        if path is None or not has_guard(path):
            return True
    except OSError as error:
        message = f"Cannot inspect installation at {root}; check access and layout"
        raise StateError(message) from error
    with installation_guard(path) as guard:
        return classify(guard).status is Status.ABSENT
