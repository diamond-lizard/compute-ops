#!/usr/bin/env python3
# Exercise same-endpoint key replacement on real files, with interruptions.
"""Neither key is usable while the replacement intent is pending."""

from typing import TYPE_CHECKING

import pytest
from pin_replace_support import (
    NEW_BYTES,
    begin,
    settled_pin,
    sibling,
)
from pin_support import TARGET, fingerprints, slot_file

from compute_ops.core.state.backup_pins_source import source_pins
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_paths import pinned_hosts, writer_tree
from compute_ops.core.state.pin_replace_files import stage_replacement
from compute_ops.core.state.pin_replace_sibling import LeftoverError, discard_leftover
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


def test_an_existing_sibling_is_refused_untouched_and_blocks_backup_until_gone(
    tmp_path: Path,
) -> None:
    settled_pin(tmp_path)
    sibling(tmp_path).write_bytes(b"foreign")
    sibling(tmp_path).chmod(0o600)
    with writer(tmp_path) as owner:
        pending = begin(owner)
        with pytest.raises(LeftoverError, match="exists"):
            stage_replacement(owner, pending, NEW_BYTES, fingerprints)
        assert sibling(tmp_path).read_bytes() == b"foreign"
        with (
            writer_tree(owner) as tree,
            pinned_hosts(tree) as hosts,
            pytest.raises(StateError, match="Unexpected known-hosts entry"),
        ):
            source_pins(hosts)
        assert discard_leftover(owner, TARGET.slot)
        with writer_tree(owner) as tree, pinned_hosts(tree) as hosts:
            assert [record.slot for record in source_pins(hosts)] == [
                slot_file(tmp_path).name
            ]


@pytest.mark.parametrize("kind", ["link", "directory", "group-readable", "extra-link"])
def test_cleanup_refuses_a_foreign_sibling_and_spares_other_entries(
    tmp_path: Path, kind: str
) -> None:
    settled_pin(tmp_path)
    entry, outside = sibling(tmp_path), tmp_path / "outside"
    other = slot_file(tmp_path).with_name("notes")
    other.write_bytes(b"keep")
    if kind == "link":
        entry.symlink_to(outside)
    elif kind == "directory":
        entry.mkdir()
    else:
        entry.write_bytes(b"x")
        entry.chmod(0o640 if kind == "group-readable" else 0o600)
        if kind == "extra-link":
            (tmp_path / "alias").hardlink_to(entry)
    with writer(tmp_path) as owner, pytest.raises(StateError):
        discard_leftover(owner, TARGET.slot)
    assert entry.is_symlink() or entry.exists()
    assert not outside.exists()
    assert other.read_bytes() == b"keep"


def test_cleanup_without_a_sibling_removes_nothing(tmp_path: Path) -> None:
    settled_pin(tmp_path)
    other = slot_file(tmp_path).with_name("notes")
    other.write_bytes(b"keep")
    with writer(tmp_path) as owner:
        assert not discard_leftover(owner, TARGET.slot)
    assert other.read_bytes() == b"keep"
    assert slot_file(tmp_path).exists()
