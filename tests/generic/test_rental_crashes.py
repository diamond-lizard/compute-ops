#!/usr/bin/env python3
# Kill a real fresh-volume rental at each boundary and reopen it, with make pytest.
"""No kill makes a duplicate create, an implicit replay or a lost obligation."""

import multiprocessing
import signal
from typing import TYPE_CHECKING

import pytest
from fake_access import EchoTransport, access_in, reopened
from fake_client import scripted_client
from fake_rental import CAPACITY, FIRST, MADE_VOLUME_ID, offer_answer, request, terms
from fake_transport import ok
from operation_support import busy
from rental_process import rent_until
from state_fixtures import decided, viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.operation_steps import finish
from compute_ops.core.state.operations import resume
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.unresolved_attempts import unresolved
from compute_ops.providers.vast.rent import rent_named_offer

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.verified_account import VerifiedAccount

# Stop: volume attempt status, whether it was recorded, instance attempts, stage.
EXPECTED = {
    "volume-sent": ("unconfirmed", False, 0, "volume_create"),
    "volume-confirmed": ("confirmed", True, 0, "instance_create"),
    "instance-sent": ("confirmed", True, 1, "instance_create"),
}


def kill_at(root: Path, account: VerifiedAccount, stop: str) -> str:
    """Pause a child at the boundary, prove it holds W and O, then kill it."""
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=rent_until, args=(root, account, stop, child))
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


@pytest.mark.parametrize("stop", sorted(EXPECTED))
def test_a_kill_keeps_the_obligation_and_never_repeats_a_create(
    tmp_path: Path, stop: str
) -> None:
    _, bound, _ = access_in(tmp_path)
    op_id = kill_at(bound.root, bound.account, stop)
    status, recorded, instances, stage = EXPECTED[stop]
    with viewed(bound.root) as db:
        rows = db.execute("SELECT status FROM attempt WHERE kind = 'volume'")
        assert rows.fetchall() == [(status,)]
        found = db.execute("SELECT native_id FROM resource").fetchall()
        assert found == ([(str(MADE_VOLUME_ID),)] if recorded else [])
        sent = db.execute("SELECT count(*) FROM attempt WHERE kind = 'instance'")
        assert sent.fetchone() == (instances,)
        assert db.execute("SELECT stage FROM operation").fetchone() == (stage,)
        assert len(unresolved(db)) == (1 if instances or not recorded else 0)
    with writer(bound.root) as owner:
        resume(owner, decided(owner, bound.account, 90), op_id)
        finish(owner, op_id)
    rooms = [ok(CAPACITY), ok(offer_answer()), ok(CAPACITY)]
    transport = EchoTransport([ok(offer_answer()), *rooms])
    with pytest.raises(StateError, match=r"Recover|Resolve"):
        rent_named_offer(
            scripted_client(transport),
            reopened(bound),
            request(volume_plan=FIRST, mount_path="/volume", terms=terms(volume=True)),
            Confirmation(given_in_advance=True),
        )
    assert "PUT" not in [item.method for item in transport.requests]
