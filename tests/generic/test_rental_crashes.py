#!/usr/bin/env python3
# Kill a real fresh-volume rental at each boundary and recover it through rent.
"""No kill makes a duplicate create, an implicit replay or a lost obligation."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import Lookup
from operation_support import busy
from readiness_fakes import VOLUME
from rent_lifecycle_support import Voices, rent_at, rows
from rental_process import Reopened, rent_until, reopen
from state_fixtures import Bound, bind, viewed
from test_rent_delivery import deleter

from compute_ops.core.rent_types import Status
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.term_reads import attached_volume
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.base import provider_observation as obs

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.resources import Target

GONE, BLIND = obs.CompleteNegative(), obs.Inconclusive.LABELS_UNAVAILABLE
EXPECTED = {
    "volume-sent": ("unconfirmed", False, 0, "volume_create", (GONE, BLIND)),
    "volume-confirmed": ("confirmed", True, 0, "instance_create", (GONE,)),
    "instance-sent": ("confirmed", True, 1, "instance_create", (GONE, BLIND)),
}
CASES = [(stop, seen) for stop, row in EXPECTED.items() for seen in row[-1]]
VOLS, INST = (
    "FROM attempt WHERE kind = 'volume'",
    "FROM attempt WHERE kind = 'instance'",
)


def kill_at(bound: Bound, stop: str) -> str:
    root, ctx = bound.root, multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=rent_until, args=(root, bound.account, stop, child))
    process.start()
    child.close()
    try:
        assert parent.poll(60)
        assert parent.recv_bytes() == b"paused"
        (lock,) = (root / "active" / "operations").glob("*.lock")
        assert busy(root, lock.stem)
        with pytest.raises(WriterBusyError), writer(root):
            pytest.fail("second writer acquired during a running rental")
    finally:
        if process.is_alive():
            process.kill()
        parent.close()
        process.join(timeout=10)
        assert process.exitcode == -signal.SIGKILL
        process.close()
    assert not busy(root, lock.stem)
    return lock.stem


def check_durable(bound: Bound, stop: str) -> None:
    root, (status, recorded, instances, stage, _) = bound.root, EXPECTED[stop]
    ((made, seen),) = rows(root, f"SELECT attempt_id, status {VOLS}")
    sent = rows(root, f"SELECT attempt_id {INST}")
    assert (seen, len(sent)) == (status, instances)
    got = rows(root, "SELECT native_id FROM resource")
    assert got == [(VOLUME.native_id,)] * recorded
    assert rows(root, "SELECT stage FROM operation") == [(stage,)]
    with viewed(root) as db:
        assert len(unresolved(db)) == int(bool(instances or not recorded))
        assert [attached_volume(db, str(a)) for (a,) in sent] == [VOLUME] * instances
    link = rows(root, "SELECT fresh_attempt_id FROM instance_terms")
    assert link == [(made,)] * instances


@pytest.mark.parametrize(("stop", "answer"), CASES)
def test_a_kill_keeps_the_obligation_and_recovery_never_replays(
    tmp_path: Path, stop: str, answer: obs.LookupResult[Target]
) -> None:
    bound = bind(tmp_path)
    op_id = kill_at(bound, stop)
    check_durable(bound, stop)
    before = rows(bound.root, "SELECT attempt_id, kind FROM attempt")
    port, voices = deleter(), Voices(bound.root, {"consent": "no"})
    site = reopen(Reopened, bound.root, bound.account, Lookup([answer]), port)
    result = rent_at(site, voices, advance=False)
    assert (site.volume_orders, site.instance_orders) == ([], [])
    after = rows(bound.root, "SELECT attempt_id, kind FROM attempt")
    assert (after, busy(bound.root, op_id)) == (before, False)
    if stop == "volume-confirmed":
        assert (result.status, port.sends) == (Status.DECLINED, [("volume", "0011")])
        assert voices.asked[-1] == ("consent", False)
    else:
        assert (result.status, port.sends, voices.asked) == (Status.BLOCKED, [], [])
