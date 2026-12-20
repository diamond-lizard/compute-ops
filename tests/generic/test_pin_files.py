#!/usr/bin/env python3
# Check pin file evidence built from an injected fingerprint reader.
"""Only exactly one fingerprint in a private regular file becomes evidence."""

from typing import TYPE_CHECKING

import pytest
from pin_support import (
    TARGET,
    fingerprints,
    never,
    pending_instance,
    slot_file,
    write_key,
)

from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_files import read_pin
from compute_ops.core.state.pin_slots import PinSlotError
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("present", [False, True])
def test_absent_and_empty_files_mean_no_key_yet(
    tmp_path: Path, *, present: bool
) -> None:
    pending_instance(tmp_path)
    if present:
        slot_file(tmp_path).touch(mode=0o600)
    with writer(tmp_path) as owner:
        assert read_pin(owner, TARGET, never) == PinFile(TARGET, None)


def test_exactly_one_fingerprint_is_evidence(tmp_path: Path) -> None:
    pending_instance(tmp_path)
    write_key(slot_file(tmp_path), "SHA256:first")
    with writer(tmp_path) as owner:
        found = read_pin(owner, TARGET, fingerprints)
    assert found == PinFile(TARGET, "SHA256:first")


@pytest.mark.parametrize("prints", [(), ("SHA256:a", "SHA256:b")])
def test_zero_or_several_fingerprints_are_refused(
    tmp_path: Path, prints: tuple[str, ...]
) -> None:
    pending_instance(tmp_path)
    slot_file(tmp_path).write_text("# not a key\n")
    slot_file(tmp_path).chmod(0o600)
    write_key(slot_file(tmp_path), *prints)
    with writer(tmp_path) as owner, pytest.raises(PinSlotError, match="exactly one"):
        read_pin(owner, TARGET, fingerprints)


@pytest.mark.parametrize("failure", [OSError("gone"), ValueError("malformed")])
def test_reader_failure_and_blank_results_are_refused(
    tmp_path: Path, failure: Exception
) -> None:
    pending_instance(tmp_path)
    write_key(slot_file(tmp_path), "SHA256:first")

    def failing(_: Path) -> tuple[str, ...]:
        raise failure

    def blank(_: Path) -> tuple[str, ...]:
        return ("",)

    with writer(tmp_path) as owner:
        with pytest.raises(PinSlotError, match="Cannot read"):
            read_pin(owner, TARGET, failing)
        with pytest.raises(PinSlotError, match="exactly one"):
            read_pin(owner, TARGET, blank)


def test_group_readable_file_is_refused_before_reading(tmp_path: Path) -> None:
    pending_instance(tmp_path)
    write_key(slot_file(tmp_path), "SHA256:first")
    slot_file(tmp_path).chmod(0o640)
    with writer(tmp_path) as owner, pytest.raises(StateError, match="private"):
        read_pin(owner, TARGET, never)


def test_file_changed_by_the_reader_is_refused(tmp_path: Path) -> None:
    pending_instance(tmp_path)
    write_key(slot_file(tmp_path), "SHA256:first")

    def racing(path: Path) -> tuple[str, ...]:
        found = fingerprints(path)
        write_key(path, "SHA256:second")
        return found

    with writer(tmp_path) as owner, pytest.raises(PinSlotError, match="changed"):
        read_pin(owner, TARGET, racing)
