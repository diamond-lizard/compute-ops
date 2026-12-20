#!/usr/bin/env python3
# Check known-hosts files copy into a private stage with make pytest.
"""Canonical boundary slots copy byte for byte; files sync before the directory."""

import hashlib
from typing import TYPE_CHECKING

from backup_pins_faults import recording
from backup_pins_support import hosts, parent_of, put, take
from installation_support import install
from pin_support import fingerprints

from compute_ops.core.state.filesystem import native_filesystem
from compute_ops.core.state.pin_slots import slot_name

if TYPE_CHECKING:
    from pathlib import Path


def test_boundary_slots_copy_exactly_into_a_private_directory(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    top = slot_name(2**63 - 1)
    put(root, top, b"top\n")
    put(root, slot_name(2))
    with parent_of(tmp_path) as base:
        taken = take(root, base, fingerprints)
    pins = taken.copied.records
    assert top == "7fffffffffffffff"
    assert [pin.slot for pin in pins] == [slot_name(1), slot_name(2), top]
    copies = taken.path / "known-hosts"
    assert [item.name for item in taken.path.iterdir()] == ["known-hosts"]
    assert copies.stat().st_mode & 0o777 == 0o700
    for pin in pins:
        live = (hosts(root) / pin.slot).read_bytes()
        assert (pin.size, pin.digest) == (len(live), hashlib.sha256(live).hexdigest())
        assert (copies / pin.slot).read_bytes() == live
        assert (copies / pin.slot).stat().st_mode & 0o777 == 0o600


def test_each_file_is_synced_before_the_directory(tmp_path: Path) -> None:
    root = tmp_path / "state"
    install(root)
    put(root, slot_name(2), b"two")
    fs, calls = recording(native_filesystem())
    with parent_of(tmp_path) as base:
        take(root, base, fingerprints, fs)
    expected = [
        ("file", slot_name(1)),
        ("file", slot_name(2)),
        ("dir", "known-hosts"),
    ]
    assert calls == expected
