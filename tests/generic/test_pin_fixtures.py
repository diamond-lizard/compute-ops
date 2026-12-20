#!/usr/bin/env python3
# Prove the pin builders reach each durable pin state through public writes.
"""Bootstrap pending, usable and pending disposal are read back, then reopened."""

from typing import TYPE_CHECKING

from attempt_support import POLICY
from pin_fixtures import bootstrap_pending, usable
from pin_support import fingerprints, slot_file
from rental_fixtures import running
from resource_fixtures import destroyed, live
from state_fixtures import viewed

from compute_ops.core.state.local_inventory import SlotState
from compute_ops.core.state.locks import writer
from compute_ops.core.state.pin_disposal import dispose
from compute_ops.core.state.pin_evidence import PinFile
from compute_ops.core.state.pin_files import read_pin
from compute_ops.core.state.pins import host_key, pending_pin
from compute_ops.core.state.removal import pending_disposal
from compute_ops.core.state.resource_inventory import recorded_all
from compute_ops.core.state.snapshots import observe

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound


def test_bootstrap_pending_has_an_intent_and_no_slot_file(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    with running(bound) as run:
        instance = run.confirm("0009")
        pending = bootstrap_pending(run, instance)
    assert pending.request.attempt_id == instance.attempt_id
    assert not slot_file(bound.root).exists()
    with viewed(bound.root) as db:
        assert pending_pin(db, pending.request.target.slot) == pending
        assert host_key(db, pending.request.target.slot) is None
    (slot,) = observe(bound.root).inventory.slots
    assert (slot.slot, slot.state) == (1, SlotState.ACTIVE)


def test_usable_pin_has_a_private_file_and_matching_key_evidence(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    with running(bound) as run:
        pending = bootstrap_pending(run, run.confirm("0009"))
        target = pending.request.target
        file = usable(run, pending, "SHA256:first")
        assert read_pin(run.owner, target, fingerprints) == file
    assert slot_file(bound.root).stat().st_mode & 0o777 == 0o600
    assert observe(bound.root).inventory.names == (slot_file(bound.root).name,)
    with viewed(bound.root) as db:
        saved = host_key(db, target.slot)
        assert saved is not None
        assert saved.file == PinFile(target, "SHA256:first")
        assert pending_pin(db, target.slot) is None


def test_destroyed_instance_leaves_a_pin_pending_disposal(
    installed_bound: Bound,
) -> None:
    bound = installed_bound
    with running(bound, POLICY) as run:
        instance = run.confirm("0009")
        usable(run, bootstrap_pending(run, instance), "SHA256:first")
    identity = instance.target.identity
    destroyed(bound, live(instance))
    with viewed(bound.root) as db:
        assert recorded_all(db) == ()
        assert pending_disposal(db, identity) is not None
    (slot,) = observe(bound.root).inventory.slots
    assert slot.state is SlotState.REMOVING
    assert slot_file(bound.root).exists()
    with writer(bound.root) as owner:
        dispose(owner, bound.account, identity, 20)
    (slot,) = observe(bound.root).inventory.slots
    assert slot.state is SlotState.RETIRED
    assert not slot_file(bound.root).exists()
