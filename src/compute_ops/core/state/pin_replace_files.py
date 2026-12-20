#!/usr/bin/env python3
# Stage and swap a same-endpoint pin file through one private sibling.
"""Only an atomic rename of a validated sibling replaces the slot file."""

import os
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.pin_files import identity, judge
from compute_ops.core.state.pin_paths import pinned_hosts, sync_hosts, writer_tree
from compute_ops.core.state.pin_replace_pending import replacing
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


def _inspect(
    owner: WriterLock, name: str, seen: list[os.stat_result | None]
) -> tuple[Path, os.stat_result | None]:
    """Apply the private-file rules to one entry; remember what was seen."""
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        info = hosts.lookup(name)
        seen.append(info)
        return hosts.path / name, info


def _recorded(owner: WriterLock, pending: PendingPin) -> PinFile:
    """Return the old key only while this exact replacement is still pending."""
    with writer_tree(owner) as tree, snapshot(tree) as db:
        current = pending_pin(db, pending.request.target.slot)
        saved = replacing(db, pending) if current == pending else None
    if saved is None:
        message = "No matching pending key replacement for this slot; recheck state"
        raise StateError(message)
    return saved.file


def stage_replacement(
    owner: WriterLock, pending: PendingPin, content: bytes, reader: Reader
) -> None:
    """Swap the verified new key in; the caller then re-reads and settles.

    The old file must still hold exactly the recorded key. ``content`` goes to
    a new private sibling, is synced, judged by ``reader`` as exactly the
    intended key, and only then renamed over the slot file, which is the
    atomic step, taken with the guard held exclusively for that short final
    section only. A failed pre-swap step leaves the old file; a failed
    post-swap sync leaves a pending replacement.
    """
    target = pending.request.target
    name, temp = slot_name(target.slot), sibling_name(target.slot)
    old = _recorded(owner, pending)
    seen: list[os.stat_result | None] = []
    held = judge(lambda: _inspect(owner, name, seen), target, reader)
    if held != old or seen[-1] is None:
        message = "The slot file no longer holds the recorded key; inspect it"
        raise PinSlotError(message)
    old_id = identity(seen[-1])
    with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        require_sibling_fits(hosts, temp)
        create_sibling(owner, hosts, temp, content)
        sync_hosts(owner, hosts)
    staged: list[os.stat_result | None] = []
    found = judge(lambda: _inspect(owner, temp, staged), target, reader)
    last = staged[-1]
    if (
        found.fingerprint != pending.request.expected_fingerprint
        or last is None
        or last.st_size != len(content)
    ):
        message = "The replacement file does not hold the intended key; discard it"
        raise PinSlotError(message)
    new_id = identity(last)
    with writer_tree(owner, exclusive=True) as tree, pinned_hosts(tree) as hosts:
        current, sibling = hosts.lookup(name), hosts.lookup(temp)
        if (
            current is None
            or identity(current) != old_id
            or sibling is None
            or identity(sibling) != new_id
        ):
            message = "A pin file changed before the swap; inspect the slot"
            raise PinSlotError(message)
        require_sibling_bytes(hosts, temp, content)
        os.rename(temp, name, src_dir_fd=hosts.fd, dst_dir_fd=hosts.fd)
        sync_hosts(owner, hosts)
