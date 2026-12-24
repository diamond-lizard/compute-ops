#!/usr/bin/env python3
# Build installations whose only proof of a provider read concerns a host key.
"""Each rented instance is confirmed by a reply, which alone proves nothing."""

from typing import TYPE_CHECKING

from destroy_support import site
from pin_fixtures import ENDPOINT, bootstrap_pending
from pin_support import write_key
from rental_fixtures import running

from compute_ops.core.state.pin_evidence import PinFile, PinRequest, PinTarget
from compute_ops.core.state.pin_reserve import reserve_slot
from compute_ops.core.state.pin_settlement import settle_pin
from compute_ops.core.state.pin_writes import begin_pin

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from rental_fixtures import Execution

    from compute_ops.core.state.pin_evidence import PendingPin

_KEY = "SHA256:first"


def bootstrapped(parent: Path) -> Site:
    """Start a bootstrap and close it without a key: only readiness remains."""
    place = site(parent)
    with running(place.bound) as execution:
        pending = bootstrap_pending(execution, execution.confirm("9"))
        _settle(execution, pending, None)
    return place


def _settle(run: Execution, pending: PendingPin, key: str | None) -> None:
    run.now += 1
    with run.step() as db:
        found = PinFile(pending.request.target, key)
        settle_pin(db, run.bound.account, pending, found, run.now)


def _independent(run: Execution) -> PendingPin:
    """Commit an independently verified key's intent on a never-bootstrapped one."""
    found = run.confirm("9")
    assert found.slot is not None
    target = PinTarget(found.target.identity, found.slot, ENDPOINT)
    request = PinRequest(target, expected_fingerprint=_KEY)
    run.now += 1
    with run.step() as db:
        return begin_pin(db, run.bound.account, request, PinFile(target, None), run.now)


def pending_pin_only(parent: Path) -> Site:
    """Leave an independent host-key write pending."""
    place = site(parent)
    with running(place.bound) as execution:
        _independent(execution)
    return place


def host_key_only(parent: Path) -> Site:
    """Record an independent host key."""
    place = site(parent)
    with running(place.bound) as execution:
        pending = _independent(execution)
        write_key(reserve_slot(execution.owner, pending), _KEY)
        _settle(execution, pending, _KEY)
    return place
