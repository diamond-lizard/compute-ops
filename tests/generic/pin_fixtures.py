#!/usr/bin/env python3
# Move a confirmed instance's host-key pin through its real durable states.
"""Intent, SSH proof, reserved file and key evidence are separate commits."""

from typing import TYPE_CHECKING

from pin_support import write_key

from compute_ops.core.state.bootstrap import record_ssh
from compute_ops.core.state.pin_evidence import PinFile, PinRequest, PinTarget
from compute_ops.core.state.pin_reserve import reserve_slot
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin

if TYPE_CHECKING:
    from rental_fixtures import Execution

    from compute_ops.core.state.pin_evidence import PendingPin
    from compute_ops.core.state.resources import Resource

ENDPOINT = "example.invalid:22"


def bootstrap_pending(
    run: Execution, instance: Resource, endpoint: str = ENDPOINT
) -> PendingPin:
    """Commit the first-use intent only; no slot file exists yet."""
    assert instance.slot is not None
    target = PinTarget(instance.target.identity, instance.slot, endpoint)
    request = PinRequest(target, attempt_id=instance.attempt_id)
    run.now += 1
    with run.step() as db:
        return begin_pin(db, run.bound.account, request, PinFile(target, None), run.now)


def usable(run: Execution, pending: PendingPin, fingerprint: str) -> PinFile:
    """Record SSH, reserve and fill the slot file, then settle its fingerprint."""
    run.now += 1
    with run.step() as db:
        record_ssh(db, run.bound.account, pending, run.now)
    write_key(reserve_slot(run.owner, pending), fingerprint)
    observed = PinFile(pending.request.target, fingerprint)
    run.now += 1
    with run.step() as db:
        settle_pin(db, run.bound.account, pending, observed, run.now)
    return observed
