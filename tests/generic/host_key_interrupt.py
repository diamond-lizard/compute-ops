#!/usr/bin/env python3
# Leave one real replacement pending at a chosen sync boundary.
"""Use the writer's actual sync dependency without patching application code."""

from typing import TYPE_CHECKING

import pytest
from host_key_scene import NEW, line
from host_sync_support import HostSync
from pin_support import slot_file

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_preview import Replacement, preview_replacement
from compute_ops.core.state.pin_replacing import replace_key
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path

    from host_key_scene import Scene


def sibling(this: Scene) -> Path:
    """Spell the replacement sibling independently of the library under test."""
    path = slot_file(this.root)
    return path.with_name(path.name + ".replace")


def interrupt(this: Scene, *, after_swap: bool = False) -> None:
    """Lose a directory sync before or after rename, leaving the intent open."""
    access = this.access
    preview = preview_replacement(
        this.root, this.account, this.held.identity, this.target.endpoint, access.reader
    )
    sync = HostSync(this.root, 3 if after_swap else 2)
    with (
        writer(this.root, sync_directory=sync) as owner,
        pytest.raises(StateError, match="sync the known-hosts directory"),
    ):
        replace_key(
            owner,
            this.account,
            Replacement(preview, NEW, line("second")),
            access.reader,
            access.clock,
        )
    assert sibling(this).exists() is not after_swap
