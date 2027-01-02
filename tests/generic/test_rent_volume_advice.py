#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_volume_advice.py
"""A report's advice to delete a volume holds where the command is then run."""

from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST, Lookup
from destroy_resume_support import VOLUME, KindPort
from destroy_support import site_from_bound
from port_support import at
from rent_delivery_support import Site, plan_of
from rental_later_recovery_support import interrupted, rows
from shown_support import shown
from state_fixtures import viewed
from test_rent_delivery import go

from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_run import destroy
from compute_ops.core.state.attempt_settlement import release
from compute_ops.core.state.attempts import read_attempt
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.resources import Target as Listed
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceId
from compute_ops.providers.base.provider_observation import (
    CompleteNegative,
    ExactMatch,
)

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.identity import ResourceKind
    from compute_ops.providers.base.provider_observation import LookupResult


def test_the_advised_deletion_passes_only_after_the_release(tmp_path: Path) -> None:
    bound = interrupted(tmp_path, "instance")
    place = site_from_bound(bound)
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)])

    def advised() -> None:
        seen = shown(place, VOLUME, "0011")
        destroy(port, place.access, at("0011", VOLUME), seen, place.plan())

    with pytest.raises(StateError, match="Recheck the unresolved instance label"):
        advised()
    assert port.sends == []
    ((key,),) = rows(bound, "SELECT attempt_id FROM attempt WHERE kind = 'instance'")
    with viewed(bound.root) as db:
        attempt = read_attempt(db, str(key))
    with writer(bound.root) as owner:
        release(owner, bound.account, attempt, place.access.clock())
    advised()
    assert port.sends == [("volume", "0011")]


def test_a_volume_delete_sent_first_still_waits_for_the_instance(
    tmp_path: Path,
) -> None:
    port = KindPort([Presence.LIVE], [Sent(Reply.REFUSED), OSError("disk full")])

    def late(kind: ResourceKind, label: str) -> LookupResult[Listed]:
        if not port.sends:  # nothing shows it until the volume delete has left
            return CompleteNegative()
        return ExactMatch(Listed(ResourceId("vast", "4242"), kind, label))

    site = Site(parent=tmp_path, port=port, instances=[LOST], lookup=Lookup([late]))
    done = go(site, plan_of(site))
    assert port.sends == [("volume", "0011"), ("instance", "4242")]
    undo = "`compute-ops destroy-volume vast:0011` once the local problem is solved"
    assert f"{undo}, only after instance vast:4242 is gone." in done.detail
