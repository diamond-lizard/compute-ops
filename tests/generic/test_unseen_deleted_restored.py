#!/usr/bin/env python3
# Check the new volume of an instance settled after a restore.
"""A real failed rental, restore, settlement, recovery and next rental."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

from acknowledged_support import ABSENT
from assessment_run_support import Operator, ports
from assessment_run_support import shown as listing
from destroy_answers import EMPTY, GONE, NOW
from destroy_recovery_support import restore
from destroy_support import site_from_bound
from fake_client import scripted_client
from fake_terminal import FakeTerminal
from fake_transport import ScriptedTransport
from port_support import at
from rent_lifecycle_support import Voices, rent_at, rows
from report_inventory_rows import vol
from sighting_support import unseen
from test_unseen_cleanup import MACHINE
from unseen_deleted_support import stuck

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.recovery.assess_results import RecoveryComplete
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.rent_types import Status
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.providers.vast.instance_preview import instance_preview_for

if TYPE_CHECKING:
    from pathlib import Path

LABEL = "SELECT label FROM attempt WHERE kind = 'volume'"


def test_the_next_rental_sends_nothing_to_it(tmp_path: Path) -> None:
    place, port = stuck(tmp_path)
    port.after = ABSENT
    restore(site_from_bound(place.bound))
    client = scripted_client(ScriptedTransport([GONE, EMPTY]))
    question = instance_preview_for(client, place.access, 4242, NOW)
    agreed = Confirmation(
        ask=lambda _: "yes", output=io.StringIO(), input_stream=FakeTerminal()
    )
    plan = Plan(agreed, DeleteBudget(2, 5), lambda _: None)
    assert destroy(port, place.access, at("4242"), question, plan) is True
    assert unseen(place.access.root) == []
    root = place.bound.root
    ((label,),) = rows(root, LABEL)
    disk = replace(vol("vast", "0011"), label=str(label), size_gb=8)
    done = resume_recovery(root, ports(Operator(root), listing(disks=(disk,))))
    assert isinstance(done, RecoveryComplete)
    voices = Voices(root, {"consent": "no"})
    assert rent_at(place, voices, advance=False).status is Status.DECLINED
    assert port.sends == [MACHINE]
