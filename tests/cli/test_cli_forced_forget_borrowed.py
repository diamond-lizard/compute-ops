#!/usr/bin/env python3
# Check that forcing over a borrowed attempt still ends its rental's cleanup.
"""A real failed rental, then a real rent run; only the providers are scripted."""

from typing import TYPE_CHECKING

from destroy_answers import EMPTY
from fake_client import scripted_client
from fake_transport import ScriptedTransport
from forget_support import answered
from rent_lifecycle_support import Voices, rent_at, rows
from resource_fixtures import adopted
from restore_preflight_support import active_database, damage
from unseen_deleted_support import stuck

from compute_ops.core.deletion_port import Target
from compute_ops.core.forget_forced import forget_forced
from compute_ops.core.rent_types import Status
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.forget_listing import VastForgetPort

if TYPE_CHECKING:
    from pathlib import Path

BORROW = (
    "UPDATE attempt SET result_id = '12', candidate_id = NULL WHERE kind = 'instance'"
)
VOLUMES = "SELECT native_id FROM resource WHERE kind = 'volume'"


def test_the_next_rental_deletes_no_volume_of_a_borrowed_attempt(
    tmp_path: Path,
) -> None:
    place, port = stuck(tmp_path)
    adopted(place.bound, "12", ResourceKind.INSTANCE)
    damage(active_database(place.bound.root), BORROW)
    volumes, sent = rows(place.bound.root, VOLUMES), list(port.sends)
    wire = VastForgetPort(scripted_client(ScriptedTransport([EMPTY, EMPTY])))
    target = Target(ResourceId("vast", "4242"), ResourceKind.INSTANCE)
    lines = forget_forced(wire, place.access, target, answered())
    assert "destroy-volume" in lines[-1]
    voices = Voices(place.bound.root, {"consent": "no"})
    done = rent_at(place, voices, advance=False)
    assert done.status is Status.DECLINED
    assert port.sends == sent
    assert rows(place.bound.root, VOLUMES) == volumes
