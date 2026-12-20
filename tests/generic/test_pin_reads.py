#!/usr/bin/env python3
# Check pin files are read through short grants with the writer's own refusals.
"""A reader needs no writer lock, and refuses every file a writer would refuse."""

from typing import TYPE_CHECKING

import pytest
from bootstrap_watch import no_grant_held
from held_writer import held_by_child
from installation_support import restore_copy
from pin_support import fingerprints, slot_file, write_key
from retrieval_support import ENDPOINT, pinned

from compute_ops.core.state.installation import installation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_evidence import PinFile, PinTarget
from compute_ops.core.state.pin_reads import read_pin_in, slot_location
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshots import local_evidence

if TYPE_CHECKING:
    from pathlib import Path


def target_of(tmp_path: Path) -> tuple[Path, PinTarget]:
    """Pin the instance and return its root with the pin's exact target."""
    held = pinned(tmp_path)
    return held.bound.root, PinTarget(held.identity, 1, ENDPOINT)


def test_a_pin_is_read_while_another_process_holds_the_writer(tmp_path: Path) -> None:
    root, target = target_of(tmp_path)
    with held_by_child(root):
        assert read_pin_in(root, target, fingerprints) == PinFile(
            target, "SHA256:first"
        )
        with installation(root) as tree:
            assert slot_location(tree, 1) == slot_file(root)


def test_an_absent_file_is_verified_absence_of_a_key(tmp_path: Path) -> None:
    root, target = target_of(tmp_path)
    slot_file(root).unlink()
    assert read_pin_in(root, target, fingerprints) == PinFile(target, None)


def test_a_file_others_can_read_is_refused(tmp_path: Path) -> None:
    root, target = target_of(tmp_path)
    slot_file(root).chmod(0o644)
    with pytest.raises(StateError, match="private"):
        read_pin_in(root, target, fingerprints)


def test_a_link_in_place_of_the_file_is_refused(tmp_path: Path) -> None:
    root, target = target_of(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    write_key(elsewhere, "SHA256:first")
    slot_file(root).unlink()
    slot_file(root).symlink_to(elsewhere)
    with pytest.raises(PinSlotError, match="non-regular"):
        read_pin_in(root, target, fingerprints)


def test_a_file_that_changes_while_it_is_read_is_refused(tmp_path: Path) -> None:
    root, target = target_of(tmp_path)

    def meddle(path: Path) -> tuple[str, ...]:
        write_key(path, "SHA256:second")
        return ("SHA256:first",)

    with pytest.raises(PinSlotError, match="changed"):
        read_pin_in(root, target, meddle)


def test_the_reader_runs_with_no_grant_held(tmp_path: Path) -> None:
    root, target = target_of(tmp_path)

    def exclusive(path: Path) -> tuple[str, ...]:
        with writer(root) as owner:
            no_grant_held(owner)
        return fingerprints(path)

    assert read_pin_in(root, target, exclusive) == PinFile(target, "SHA256:first")


def test_a_tree_switched_between_the_inspections_reads_as_changed(
    tmp_path: Path,
) -> None:
    root, target = target_of(tmp_path)

    def switch(_: Path) -> tuple[str, ...]:
        restore_copy(root, local_evidence(root).observed)
        return ("SHA256:first",)

    with pytest.raises(PinSlotError, match="changed"):
        read_pin_in(root, target, switch)
