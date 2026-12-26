#!/usr/bin/env python3
# Check what a failed rental's cleanup says of an instance it finds gone.
"""The key sight of the cleanup's proof changes the text and nothing else."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from key_sight_support import SEES, UNSHOWN, sighted_as
from rent_delivery_support import Site, plan_of, ports_of
from test_rent_delivery import go
from test_unseen_cleanup import DISK, MACHINE, Hidden, never_ready

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.providers.base.verified_account import UNSEEN_INSTANCES_WARNING

if TYPE_CHECKING:
    from pathlib import Path
    from typing import NoReturn

    from compute_ops.core.rental_sighting import Sight
    from compute_ops.core.state.resources import Resource


@pytest.mark.parametrize("sighted", [SEES, UNSHOWN], ids=["sighted", "unproven"])
def test_an_instance_found_gone_warns_only_for_an_unproven_key(
    tmp_path: Path, *, sighted: bool
) -> None:
    port = Hidden([Presence.ABSENT], [Sent(Reply.UNKNOWN), Sent(Reply.DELETED)])
    place = Site(parent=tmp_path, port=port)
    give_up = never_ready(sighted=True)

    def target(found: Resource, seen: Sight, extra: object) -> NoReturn:
        place.market.account = sighted_as(place.bound, sighted)
        give_up(found, seen, extra)

    done = go(place, plan_of(place), replace(ports_of(place), target=target))
    assert port.sends == [MACHINE, DISK]
    assert done.cleanup is not None
    machine, disk = done.cleanup.results
    assert (machine.status, disk.status) == (Status.GONE, Status.DELETED)
    warning = "" if sighted else f". {UNSEEN_INSTANCES_WARNING}"
    assert machine.detail == f"instance vast:4242 is gone{warning}"
    assert disk.detail == "volume vast:0011 is deleted"
