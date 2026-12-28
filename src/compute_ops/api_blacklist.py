#!/usr/bin/env python3
# Imported through compute_ops.maintenance: list a machine where state may be absent.
"""Create the state with the machine listed, or add it to the state there is."""

from typing import TYPE_CHECKING

from compute_ops.api_storage import publish_state
from compute_ops.core.blacklist_changes import blacklist_machine, checked_reason
from compute_ops.core.state.blacklist_types import BlacklistEntry
from compute_ops.core.state.blacklist_writes import Addition, bounded
from compute_ops.core.state.publication_existing import StatePresentError
from compute_ops.core.state.state_root import real_root

if TYPE_CHECKING:
    from compute_ops.api_storage import DurableStorage
    from compute_ops.api_types import VastSession
    from compute_ops.core.state.blacklist_types import Machine


def blacklist_on_new_state(
    session: VastSession,
    durable: DurableStorage,
    machine: Machine,
    reason: str | None = None,
) -> Addition:
    """Create the session's state area with ``machine`` already on its blacklist.

    It is created as ``bind_state`` creates it, in one step with the entry.
    Where the area is already there, the account is checked in the same way and
    the machine is added as ``blacklist_machine`` adds it: one already listed
    keeps its entry, and the result says so. Without ``reason`` the entry says
    that none was given; a blank one raises ``ValueError`` before anything is
    created.
    """
    said = checked_reason(reason)
    state = session.state
    root = real_root(state.root)
    now = state.clock()
    entry = bounded(BlacklistEntry(machine=machine, added_at=now, reason=said))
    try:
        publish_state(session, root, durable, entry)
    except StatePresentError:
        return blacklist_machine(root, machine, state.clock, reason)
    return Addition(entry, added=True)
