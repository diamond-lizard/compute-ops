#!/usr/bin/env python3
# Imported through compute_ops.maintenance: list machines where state may be absent.
"""Create the state with the machines listed, or add them to the state there is."""

from typing import TYPE_CHECKING

from compute_ops.api_storage import publish_state
from compute_ops.core.blacklist_additions import checked_addition, operator_entries
from compute_ops.core.blacklist_changes import blacklist_machines
from compute_ops.core.state.blacklist_writes import Addition, bounded
from compute_ops.core.state.publication_existing import StatePresentError
from compute_ops.core.state.state_root import real_root

if TYPE_CHECKING:
    from compute_ops.api_storage import DurableStorage
    from compute_ops.api_types import VastSession
    from compute_ops.core.state.machine_ids import MachineIds


def blacklist_machines_on_new_state(
    session: VastSession,
    durable: DurableStorage,
    provider: str,
    machine_ids: MachineIds,
    reason: str | None = None,
) -> Addition:
    """Create the session's state area with the machines already on its blacklist.

    It is created as ``bind_state`` creates it, in one step with the entries.
    Where the area is already there, the account is checked in the same way and
    the machines are added as ``blacklist_machines`` adds them: one already
    listed keeps its entry, and the result says so. Without ``reason`` the
    entries say that none was given. A blank one or more than 1,000 machines
    raise ``ValueError`` before anything is created.
    """
    said = checked_addition(provider, machine_ids, reason)
    state = session.state
    root = real_root(state.root)
    new = operator_entries(provider, machine_ids, state.clock(), said)
    entries = tuple(bounded(entry) for entry in new)
    try:
        publish_state(session, root, durable, entries)
    except StatePresentError:
        return blacklist_machines(root, provider, machine_ids, state.clock, reason)
    return Addition(entries, ())
