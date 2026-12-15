#!/usr/bin/env python3
# Verify managed consumers refuse real same-device mount crossings.
"""Use private bind mounts in a spawned child, and skip visibly if unavailable."""

import multiprocessing
import sys
from typing import TYPE_CHECKING

import pytest
from mount_cases import run
from mount_state import preserved
from mount_table import CASES

if TYPE_CHECKING:
    from pathlib import Path

    from mount_cases import Report

pytestmark = pytest.mark.skipif(
    sys.platform != "linux", reason="needs Linux user and mount namespaces"
)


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
    control, outcome, opens, before, copied, after = report
    assert control == case.control
    assert all(text in outcome for text in case.expected), outcome
    assert all(
        any(event == kind and part in path for kind, part in case.opens)
        for event, path in opens
    )
    assert after == copied
    assert preserved(case, root) == before
    assert not case.target(root).is_mount()
