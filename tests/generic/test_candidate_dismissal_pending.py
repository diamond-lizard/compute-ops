#!/usr/bin/env python3
# Check a dismissal leaves a begun volume delete startable again, with make pytest.
"""The rental's own delete is retired; an explicit one then removes the volume."""

from typing import TYPE_CHECKING

import pytest
from candidate_dismissal_support import FOREIGN, Case
from candidate_release_support import NONE
from create_attempt_support import Lookup
from destroy_answers import DELETED, LISTED
from destroy_ledger import recorded
from destroy_resume_support import KindPort
from destroy_support import destroy_volume, site_from_bound
from fake_transport import ScriptedTransport
from rental_fixtures import running
from rental_recovery_support import drive, failed, original, tries

from compute_ops.core.deletion_port import Sent
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.provider_observation import ExactMatch

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

LATE = "An earlier delete request may still take effect"


@pytest.mark.parametrize(
    ("reply", "may_land"), [(Reply.IN_USE, False), (Reply.UNKNOWN, True)]
)
def test_a_begun_volume_delete_can_be_started_again(
    installed_bound: Bound, reply: Reply, *, may_land: bool
) -> None:
    port = KindPort([Presence.LIVE], [Sent(reply), Sent(Reply.DELETED)])
    lookup = Lookup([NONE], held=[NONE, NONE, ExactMatch("other")])
    with failed(installed_bound) as rental:
        rental.unclear("77")
        drive(rental, installed_bound, lookup, port, original(rental))
    assert [kind for kind, _, _ in tries(installed_bound)] == ["volume"]
    at = Case(installed_bound, rental.attempt)
    at.script([FOREIGN])
    at.forget()
    assert (LATE in at.out.getvalue()) is may_land
    with (
        pytest.raises(StateError, match="Acknowledge"),
        running(installed_bound),
    ):
        pass
    place = site_from_bound(installed_bound)
    destroy_volume(place, ScriptedTransport([LISTED, DELETED]))
    assert ("volume", "11") not in recorded(place)
    with running(installed_bound):
        pass
