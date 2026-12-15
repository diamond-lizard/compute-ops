#!/usr/bin/env python3
# Verify managed consumers refuse real same-device mount crossings.
"""Use private bind mounts in a spawned child, and skip visibly if unavailable."""

import multiprocessing
import os
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from mount_cases import run
from mount_state import preserved, wal_kept, wal_shape
from mount_table import CASES

if TYPE_CHECKING:
    from mount_cases import Report

pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="needs Linux user and mount namespaces"
)


_OCTAL = re.compile(rb"\\([0-7]{3})")


def _mounted_below(path: Path) -> bool:
    """Read this process's mount table; the child's private mounts must be gone."""
    for line in Path("/proc/self/mountinfo").read_bytes().splitlines():
        point = _OCTAL.sub(lambda m: bytes([int(m[1], 8)]), line.split()[4])
        if Path(os.fsdecode(point)).is_relative_to(path):
            return True
    return False


def _spawn(name: str, root: Path) -> Report | str:
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=run, args=(name, str(root), sender))
    process.start()
    sender.close()
    try:
        if not receiver.poll(60):
            pytest.fail("mount crossing case did not report")
        report: Report | str = receiver.recv()
    finally:
        process.join(timeout=10)
        if process.is_alive():
            process.kill()
            process.join()
        receiver.close()
    assert process.exitcode == 0
    return report


@pytest.mark.parametrize("name", sorted(CASES))
def test_consumer_refuses_real_crossing(tmp_path: Path, name: str) -> None:
    root = tmp_path / "state"
    case = CASES[name]
    report = _spawn(name, root)
    if isinstance(report, str):
        pytest.skip(report)
    control, outcome, opens, before, copied, after, wal_before, wal_after = report
    assert control == case.control
    if case.outcome is not None:
        assert outcome == case.outcome
    else:
        crossing = f"Managed state crosses a mount: {case.target(root).name}"
        assert all(text in outcome for text in (crossing, *case.expected)), outcome
    assert case.permits(opens), opens
    if case.wal is not None:
        assert wal_shape(wal_before) == case.wal
    assert wal_kept(wal_before, wal_after)
    assert after == copied
    assert preserved(case, root) == before
    assert not _mounted_below(tmp_path)
