#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_hosts.py
"""A library's host keeps its own Ctrl-C handling, and is promised nothing else."""

import multiprocessing
import signal
from concurrent.futures import ThreadPoolExecutor
from typing import TYPE_CHECKING

import pytest
from held_interrupt_process import own_handler
from held_interrupt_rig import mismatch, rigged
from held_interrupt_support import BOTH
from rent_delivery_support import plan_of
from test_rent_delivery import go

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")

THEIRS = "What Ctrl-C does now depends on the program which runs compute-ops."


def test_outside_the_main_thread_no_handler_is_installed(tmp_path: Path) -> None:
    presses = {"account check": 1}
    site, ports, steps, port = rigged(tmp_path, presses, world=mismatch())
    handlers: list[object] = []
    steps.send = lambda: handlers.append(signal.getsignal(signal.SIGINT))
    plan = plan_of(site)
    with ThreadPoolExecutor(max_workers=1) as pool:
        done = pool.submit(go, site, plan, ports).result(timeout=60)
    assert handlers == [signal.default_int_handler]
    assert (done.status, done.held_back, port.sends) == (Status.FAILED, False, BOTH)
    (line,) = [x for x in steps.seen if "Ctrl-C" in x]
    assert line.endswith(THEIRS)


def test_a_handler_of_the_program_is_left_in_place(tmp_path: Path) -> None:
    context = multiprocessing.get_context("spawn")
    parent, child = context.Pipe()
    process = context.Process(target=own_handler, args=(tmp_path, child))
    process.start()
    child.close()
    try:
        assert parent.poll(60)
        noted, kept, held_back, sends, said = parent.recv()
    finally:
        process.join(timeout=10)
        if process.is_alive():
            process.kill()
            process.join(timeout=10)
        parent.close()
    assert (noted, kept, held_back, sends) == (2, True, False, BOTH)
    (line,) = said
    assert line.endswith(THEIRS)
