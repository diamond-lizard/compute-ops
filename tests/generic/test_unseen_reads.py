#!/usr/bin/env python3
# Check one-off reads of a seen instance, and refusal beside outstanding charges.
"""Scripted HTTP and fake time; the state and rental paths are real."""

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from destroy_support import site_from_bound
from fake_client import scripted_client
from fake_waiting import FakeClock, instant_waiting
from port_support import at
from rental_charge_support import exhaust
from test_unseen_startup import Hiding
from test_unseen_startup_later import Unreadable
from unheeded_support import unheeded
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW, RUNNING

from compute_ops.core.rent_types import Status
from compute_ops.core.unverified_pin import UnverifiedPinError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.verified_account import VerifiedAccount
from compute_ops.providers.vast.rental_adapter_recheck import seen_target

if TYPE_CHECKING:
    from compute_ops.providers.base.ssh_target import SshTarget

PROOF = VerifiedAccount("vast", "a:b", 1)


def read(wire: Hiding) -> SshTarget:
    wire.record = dict(RUNNING)
    ref, client = ResourceId("vast", str(NEW)), scripted_client(wire)
    waiting = instant_waiting(FakeClock())
    key = Path("/keys/vast")
    return seen_target(client, key, ref, lambda: PROOF, waiting, report=unheeded)


def test_a_listed_instance_is_read_again_after_a_missed_read() -> None:
    wire = Hiding({1, 2}, listed=True)
    assert read(wire).host == RUNNING["ssh_host"]
    assert wire.reads == 3


def test_an_instance_both_reads_omit_is_refused_at_once() -> None:
    wire = Hiding(range(1, 9), listed=False)
    with pytest.raises(UnverifiedPinError, match="no longer lists"):
        read(wire)
    assert wire.reads == 1


def test_outstanding_charges_do_not_lead_to_a_question(tmp_path: Path) -> None:
    rig = Rig(tmp_path, wire=Unreadable(range(10**6), listed=False))
    assert rig.rent().status is Status.FOLLOW_UP
    exhaust(site_from_bound(rig.bound), at("7"))
    refused = rig.rent()
    assert refused.status is Status.BLOCKED
    assert "never shown" in refused.detail
    assert len(rig.wire.sent("PUT")) == 1
