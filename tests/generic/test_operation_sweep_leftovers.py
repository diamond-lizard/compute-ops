#!/usr/bin/env python3
# Check when an old lock file goes and when it stays, with make pytest.
"""A real killed writer leaves one; a declined rental and a report keep it."""

import multiprocessing
import os
import signal
from typing import TYPE_CHECKING

from installation_support import install
from operation_support import destroy, object_path, refuse
from rent_delivery_support import Site
from rent_lifecycle_support import Voices, rent_at
from rental_fixtures import running

from compute_ops.core.rent_types import Status
from compute_ops.core.state.locks import writer
from compute_ops.core.state.rejections import Rejection, reject
from compute_ops.core.state.snapshot_bracket import bracket

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path


def _die_after_a_job(root: Path, pipe: Connection) -> None:
    with writer(root) as owner:
        pipe.send_bytes(refuse(owner).encode())
        os.kill(os.getpid(), signal.SIGKILL)


def test_the_file_a_killed_writer_left_goes_at_the_next_begin(tmp_path: Path) -> None:
    install(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_die_after_a_job, args=(tmp_path, child))
    process.start()
    child.close()
    try:
        assert parent.poll(30)
        left = object_path(tmp_path, parent.recv_bytes().decode())
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        process.close()
    assert left.is_file()
    with writer(tmp_path) as owner:
        destroy(owner)
    assert not left.exists()


def test_a_declined_rental_and_a_report_remove_nothing(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=None)
    bound = site.bound
    with running(bound) as run:
        sent = run.attempt
        with run.step() as db:
            reject(db, bound.account, sent.attempt_id, Rejection.REFUSED, 2)
    voices = Voices(bound.root, {"consent": "no"})
    done = rent_at(site, voices, advance=False)
    bracket(bound.root, lambda _: None)
    assert (done.status, voices.asked[-1]) == (Status.DECLINED, ("consent", False))
    assert object_path(bound.root, sent.op_id).is_file()
