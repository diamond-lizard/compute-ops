#!/usr/bin/env python3
# Stop a disposable child at observed native publication boundaries for make pytest.
"""Decorate actual kernel effects; never substitute a transaction or its result."""

import sys
from dataclasses import replace
from typing import TYPE_CHECKING

from publication_crash_barrier import Boundary as _Boundary
from publication_support import publish_copy, storage
from state_support import ACCOUNT

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.locks import writer
from compute_ops.core.state.publication import ensure_bound

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.core.state.blacklist_types import BlacklistEntry
    from compute_ops.core.state.transactions import Stamp


def run(
    root: Path,
    phase: str,
    prior: Stamp | tuple[BlacklistEntry, ...] | None,
    pipe: Connection,
) -> None:
    """Run in a spawned, isolated interpreter only.

    ``prior`` is the installation to replace; without one this is a first use,
    with the blacklist entries it was given, if any.
    """
    cut = _Boundary(root, phase, pipe, native_filesystem())
    fs = replace(cut.native, rename=cut.rename, sync_directory=cut.sync)
    sys.addaudithook(cut.audit)
    if phase == "committing":
        sys.setprofile(cut.observe_sqlite)
    if prior is None or isinstance(prior, tuple):
        with writer(root, create=True) as owner:
            media = storage(root.parent, fs)
            ensure_bound(owner, media, lambda: ACCOUNT, prior or ())
    else:
        publish_copy(root, prior, storage(root.parent, fs))
