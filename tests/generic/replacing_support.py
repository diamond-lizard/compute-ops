#!/usr/bin/env python3
# Remove an instance while its key replacement is pending, for disposal tests.
"""Real writers and files; the intent, the sibling and the removal are all real."""

from typing import TYPE_CHECKING

from deletion_support import LIVE
from handoff_support import explicit
from installation_support import install
from observation_support import advance
from operation_support import decision
from pin_replace_support import NEW_BYTES, begin, sibling
from pin_support import slot_file, slot_state, write_key

from compute_ops.core.state.backup_pins_source import source_pins
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import settle
from compute_ops.core.state.pin_paths import pinned_hosts, writer_tree

if TYPE_CHECKING:
    from pathlib import Path

ME = LIVE.identity


def private(path: Path, content: bytes) -> None:
    """Write a private regular file the way the library's own files look."""
    path.write_bytes(content)
    path.chmod(0o600)


def interrupted(root: Path) -> None:
    """Remove the instance while its replacement intent and sibling are pending."""
    install(root)
    slot_file(root).unlink()
    with writer(root) as owner:
        advance(owner, "successful")
    write_key(slot_file(root), "SHA256:first")
    with writer(root) as owner:
        begin(owner)
    private(sibling(root), NEW_BYTES)
    with writer(root) as owner:
        _, receipt = explicit(owner)
        settle(owner, decision(owner, 12), receipt)
    assert slot_state(root) == "removing"


def backup_names(root: Path) -> list[str]:
    """Inventory the live directory the way a backup does."""
    with writer(root) as owner, writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
        return [record.slot for record in source_pins(hosts)]
