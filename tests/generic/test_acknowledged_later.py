#!/usr/bin/env python3
# Check forgetting, and an unseen acknowledgement which is seen later.
"""The unseen state is written as released versions write it, with make pytest."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from acknowledged_support import ABSENT, ACK, LIVE, UNKNOWN, acknowledging
from destroy_answers import EMPTY, GONE
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_resume_support import KindPort
from library_api_support import answering, session_at
from port_support import at, forget_absent
from shown_support import shown

from compute_ops.core.destroy_gone import UnseenPendingError
from compute_ops.core.destroy_run import destroy
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.rent_unseen import look_for_unseen
from compute_ops.core.state.locks import writer
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy
from compute_ops.lifecycle import destroy as destroy_supported
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

POLICY = DestroyPolicy(DeleteBudget(2, 5), None, lambda _: None)


def test_forgetting_an_absent_one_records_it_as_forgotten(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place)
    port, plan = acknowledging(LIVE), place.plan()
    with pytest.raises(AcknowledgedError):
        destroy(port, place.access, at(), shown(place), plan)
    forget_absent(place, ResourceKind.INSTANCE, "9")
    assert deletions(place) == (("instance", "9", "forgotten"),)
    assert recorded(place) == ()


def test_an_unseen_acknowledgement_is_settled_after_a_sighting(
    installed_site: Site,
) -> None:
    place = installed_site
    instance(place, unseen=True)
    preview = replace(shown(place), unlisted=True)
    hidden = KindPort([ABSENT, ABSENT, UNKNOWN], [ACK])
    with pytest.raises(UnseenPendingError):
        destroy(hidden, place.access, at(), preview, place.plan())
    seen = KindPort([LIVE])
    with writer(place.access.root) as owner:
        look_for_unseen(owner, place.access, rc.resolving(place, seen))
    session, _ = session_at(place, GONE, EMPTY, EMPTY)
    destroy_supported(session, at(), answering("yes"), POLICY)
    assert deletions(place) == (("instance", "9", "deleted"),)
    assert recorded(place) == ()
    assert seen.sends == []
