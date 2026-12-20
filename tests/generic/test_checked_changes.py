#!/usr/bin/env python3
# Check a changed key, file or local state stops a checked connection before ssh.
"""Local state may move between steps, but never unnoticed before the runner."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from bootstrap_watch import no_grant_held
from checked_provider import provider
from checked_support import (
    ACCOUNT,
    PIN_LINE,
    DuringCopyRead,
    RecordingRunner,
    kept_pin,
    record_fingerprints,
)
from held_writer import held_by_child
from pin_support import slot_file
from state_fixtures import committed

from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.providers.vast.checked_connection import run_checked

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from retrieval_support import Pinned


def run_with_change(held: Pinned, action: Callable[[], None]) -> RecordingRunner:
    """Run while ``action`` happens during the private copy's fingerprint read."""
    reader = DuringCopyRead(action)
    access, _ = provider(held)
    pins = replace(access.pins, reader=reader)
    runner = RecordingRunner()
    with pytest.raises(StateError):
        run_checked(replace(access, pins=pins), held.identity, "uptime", runner)
    return runner


def test_a_file_rewritten_while_the_copy_is_checked_runs_nothing(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)
    path = slot_file(held.bound.root)

    def rewrite() -> None:
        path.write_text(PIN_LINE + "# n\n")

    runner = run_with_change(held, rewrite)
    assert runner.commands == []


def test_a_recorded_key_replaced_while_the_copy_is_checked_runs_nothing(
    tmp_path: Path,
) -> None:
    held = kept_pin(tmp_path, carried=True)

    def replace_key() -> None:
        with writer(held.bound.root) as owner, committed(owner, ACCOUNT) as db:
            db.execute("UPDATE host_key SET fingerprint = 'SHA256:other'")

    assert run_with_change(held, replace_key).commands == []


def test_no_grant_is_held_while_any_fingerprint_is_read(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=True)
    root = held.bound.root

    def exclusive(path: Path) -> tuple[str, ...]:
        with writer(root) as owner:
            no_grant_held(owner)
        return record_fingerprints(path)

    access, _ = provider(held)
    pins = replace(access.pins, reader=exclusive)
    runner = RecordingRunner()
    run_checked(replace(access, pins=pins), held.identity, "uptime", runner)
    assert len(runner.commands) == 1


def test_a_writer_held_elsewhere_does_not_block_the_check(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=True)
    access, _ = provider(held)
    runner = RecordingRunner()
    with held_by_child(held.bound.root):
        run_checked(access, held.identity, "uptime", runner)
    assert len(runner.commands) == 1
