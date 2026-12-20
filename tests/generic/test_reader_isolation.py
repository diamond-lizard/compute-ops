#!/usr/bin/env python3
# Exercise reader-local fault and scheduling dependencies with make pytest.
"""One instrumented observation must not change other readers' results."""

import errno
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Event, Thread, current_thread
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from operation_support import start

from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness, probe
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.snapshot_bracket import bracket
from compute_ops.core.state.snapshots import observe

if TYPE_CHECKING:
    from contextlib import ExitStack
    from pathlib import Path

    from compute_ops.core.state.installation import Installation


def _busy_open(_stack: ExitStack, _directory: int, _name: str) -> int:
    """Report EAGAIN before a file descriptor is available for flock."""
    raise BlockingIOError(errno.EAGAIN, "unavailable")


def test_busy_open_error_is_not_flock_contention(tmp_path: Path) -> None:
    install(tmp_path)
    inspect = partial(probe, opener=_busy_open)
    with writer(tmp_path) as owner:
        start(owner)
        (uncertain,) = observe(tmp_path, probe_lock=inspect).operations
        assert uncertain.liveness is Liveness.UNKNOWN
        (normal,) = observe(tmp_path).operations
        assert normal.liveness is Liveness.ACTIVE
        with pytest.raises(StateError, match="inspect state locks"):
            bracket(tmp_path, lambda _: pytest.fail("unsafe join"), probe_lock=inspect)


def test_only_the_selected_reader_uses_the_pausing_probe(tmp_path: Path) -> None:
    install(tmp_path)
    paused = Event()
    release = Event()
    entries: list[tuple[Thread, str]] = []

    def pause(tree: Installation, key: str) -> Liveness:
        entries.append((current_thread(), key))
        result = probe(tree, key)
        if not paused.is_set():
            paused.set()
            assert release.wait(timeout=10)
        return result

    with writer(tmp_path) as owner, ThreadPoolExecutor(1) as pool:
        key = start(owner).op_id
        reader = pool.submit(observe, tmp_path, probe_lock=pause)
        try:
            assert paused.wait(timeout=10)
            ordinary = observe(tmp_path)
            assert not reader.done()
            assert ordinary.operations[0].liveness is Liveness.ACTIVE
        finally:
            release.set()
        assert reader.result(timeout=10) == ordinary
    ((selected, observed),) = entries
    assert selected is not current_thread()
    assert observed == key


def test_inventory_probes_both_sides_with_the_same_reader(tmp_path: Path) -> None:
    install(tmp_path)
    events: list[str] = []

    def record(tree: Installation, key: str) -> Liveness:
        events.append(key)
        return probe(tree, key)

    with writer(tmp_path) as owner:
        key = start(owner).op_id
        bracket(tmp_path, lambda _: events.append("inventory"), probe_lock=record)
    assert events == [key, "inventory", key]
