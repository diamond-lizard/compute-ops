#!/usr/bin/env python3
# Imported through compute_ops.maintenance: qualify storage and bind a new area.
"""Durability is the caller's declaration; continuity and capability are checked."""

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.filesystem_sync import Anchor
from compute_ops.core.state.lock_descriptors import descriptor
from compute_ops.core.state.locks import writer
from compute_ops.core.state.managed_paths import directory_identity
from compute_ops.core.state.publication import ensure_bound
from compute_ops.core.state.publication_context import Storage
from compute_ops.core.state.restore_anchor import require_anchored
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.state_root import real_root

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.api_types import VastSession
    from compute_ops.core.state.blacklist_types import BlacklistEntry

_DIRECTORY = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY


@dataclass(frozen=True, slots=True)
class DurableStorage:
    """A directory above the state area that you have made durable yourself.

    ``ancestor`` must already exist, be an absolute resolved path on a local
    disk filesystem, and survive a crash independently of the state area: it
    was provisioned and synced before this library was asked to use it. The
    library cannot establish that. It does refuse a path that moves or crosses
    a mount, and a filesystem lacking the operations publication needs.
    """

    ancestor: Path


@dataclass(frozen=True, slots=True)
class RestoreSource:
    """The backup to install and an existing private directory to check it in."""

    backup: Path
    scratch: Path


def qualified_storage(declared: DurableStorage) -> Storage:
    """Pin the identity and mount of the declared ancestor for one operation."""
    native = native_filesystem()
    try:
        with descriptor(declared.ancestor, _DIRECTORY) as fd:
            anchor = Anchor(declared.ancestor, directory_identity(fd), native.mount(fd))
    except OSError as error:
        message = f"Cannot inspect {declared.ancestor}: {error.strerror}"
        raise StateError(message) from error
    return Storage(native, (anchor,))


def bind_state(session: VastSession, durable: DurableStorage) -> None:
    """Create the session's state area, bound to the account proven now.

    An area already bound to that account is left as it is. Lost, interrupted
    or foreign state is refused, and nothing is migrated. The ancestor must be
    above where the state root really leads.
    """
    publish_state(session, real_root(session.state.root), durable, ())


def publish_state(
    session: VastSession,
    root: Path,
    durable: DurableStorage,
    entries: tuple[BlacklistEntry, ...],
) -> None:
    """Publish state at ``root`` where none is, with ``entries`` on its blacklist.

    Otherwise do what ``bind_state`` says of existing state; with ``entries``,
    then raise ``StatePresentError``, for they were not written.
    """
    if durable.ancestor not in root.parents:
        message = "The durable directory must be above the state area"
        raise StateError(message)
    storage = qualified_storage(durable)
    require_anchored(root, storage)
    with writer(root, create=True, inputs=storage) as owner:
        ensure_bound(owner, storage, session.state.verify, entries)
