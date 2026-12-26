#!/usr/bin/env python3
# Imported by rent preparation and admission: say why unseen instances stop a rental.
"""A rental rents only with no unseen instance pending and none just seen."""

from typing import TYPE_CHECKING

from compute_ops.core.exit_text import unseen_exits
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.sightings import has_sighting
from compute_ops.core.state.unseen_instances import unseen_instances

if TYPE_CHECKING:
    from collections.abc import Iterable
    from pathlib import Path

    from compute_ops.core.state.unseen_instances import UnseenInstance
    from compute_ops.core.tool_identity import ToolIdentity


def pending_unseen(root: Path) -> tuple[UnseenInstance, ...]:
    """Read every pending unseen instance from the current state."""
    with installation(root) as tree, snapshot(tree) as db:
        return unseen_instances(db)


def seen_since(
    root: Path, before: Iterable[UnseenInstance]
) -> tuple[UnseenInstance, ...]:
    """Return those of ``before`` which a provider read has shown by now.

    One no longer pending may have been settled without ever being shown.
    """
    with installation(root) as tree, snapshot(tree) as db:
        return tuple(item for item in before if has_sighting(db, item.attempt_id))


def unseen_stops(
    seen: Iterable[UnseenInstance],
    pending: Iterable[UnseenInstance],
    tool: ToolIdentity,
) -> list[str]:
    """Say why unseen instances stop this rental: still pending, or just seen."""
    lines = [
        f"The provider has never shown {item}; it may exist and be billing. "
        "Nothing is rented while it is pending; check the provider's console. "
        f"{unseen_exits(tool, item.instance, misfit=item.misfit)}"
        for item in pending
    ]
    lines += [
        f"The provider showed {item} for the first time; nothing was rented. "
        "Check it, then run the rental again"
        for item in seen
    ]
    return lines
