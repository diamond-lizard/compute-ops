#!/usr/bin/env python3
# Publish a verified key record into a pin slot holding no key or an older one.
"""A private sibling is synced and judged, then one atomic rename inside the guard."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_files import identity, judge
from compute_ops.core.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from compute_ops.core.state.pin_replace_sibling import (
    create_sibling,
    require_sibling_bytes,
    require_sibling_fits,
    sibling_name,
)
from compute_ops.core.state.pin_slots import PinSlotError, slot_name
from compute_ops.core.state.pins import pending_pin
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.locks import WriterLock
    from compute_ops.core.state.pin_evidence import PendingPin, PinFile
    from compute_ops.core.state.pin_files import Reader


def _look(
    owner: WriterLock, name: str, seen: list[os.stat_result | None]
) -> tuple[Path, os.stat_result | None]:
    """Apply the private-file rules to one entry; remember what was seen."""
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        info = hosts.lookup(name)
        seen.append(info)
        return hosts.path / name, info


def _require_pending(owner: WriterLock, pending: PendingPin) -> None:
    """Refuse unless this exact intent is still the one stored for the slot."""
    with writer_tree(owner) as tree, snapshot(tree) as db:
        current = pending_pin(db, pending.request.target.slot)
    if current != pending:
        message = "No matching pending pin write for this slot; recheck state"
        raise StateError(message)


def stage_first(
    owner: WriterLock, pending: PendingPin, content: bytes, reader: Reader, old: PinFile
) -> None:
    """Put ``content`` in the slot, which must still be exactly ``old`` as shown.

    ``old`` is no key (an absent or empty file) or the recorded key of another
    endpoint. The content goes to a new private sibling, is synced and judged
    as exactly the intended key, and only then renamed into place; that rename,
    taken with the guard held alone, is the single publishing step. A failure
    before it leaves the slot as it was; one after it leaves a pending intent.
    """
    target = pending.request.target
    name, temp = slot_name(target.slot), sibling_name(target.slot)
    _require_pending(owner, pending)
    seen: list[os.stat_result | None] = []
    if judge(lambda: _look(owner, name, seen), old.target, reader) != old:
        message = "The slot file is not as it was shown; inspect it"
        raise PinSlotError(message)
    before = None if seen[-1] is None else identity(seen[-1])
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        require_sibling_fits(hosts, temp)
        create_sibling(owner, hosts, temp, content)
        sync_hosts(owner, hosts)
    staged: list[os.stat_result | None] = []
    found = judge(lambda: _look(owner, temp, staged), target, reader)
    last = staged[-1]
    if (
        found.fingerprint != pending.request.expected_fingerprint
        or last is None
        or last.st_size != len(content)
    ):
        message = "The new file does not hold the intended key; discard it"
        raise PinSlotError(message)
    with writer_tree(owner, exclusive=True) as tree, pinned_hosts(tree) as hosts:
        current, sibling = hosts.lookup(name), hosts.lookup(temp)
        moved = (current is None) != (before is None) or (
            current is not None and identity(current) != before
        )
        if moved or sibling is None or identity(sibling) != identity(last):
            message = "A pin file changed before it was published; inspect the slot"
            raise PinSlotError(message)
        require_sibling_bytes(hosts, temp, content)
        os.rename(temp, name, src_dir_fd=hosts.fd, dst_dir_fd=hosts.fd)
        sync_hosts(owner, hosts)
