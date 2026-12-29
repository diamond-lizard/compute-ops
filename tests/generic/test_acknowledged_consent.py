#!/usr/bin/env python3
# Check account proof, volume deletes and the later destroy, with make pytest.
"""A later destroy settles an absent acknowledged instance and sends nothing."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, ACK, LIVE, acknowledging, saved
from destroy_answers import DELETED, EMPTY, GONE, LISTING, deletes
from destroy_answers import LIVE as SHOWN
from destroy_ledger import deletions, recorded
from destroy_records import pinned_instance
from destroy_resume_support import VOLUME, KindPort
from library_api_support import answering, session_at
from pin_support import slot_file
from port_support import at
from resource_fixtures import adopted
from shown_support import shown
from state_fixtures import ScriptedOwner
from state_support import ACCOUNT

from compute_ops.core.destroy_run import destroy
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.state.schema import StateError
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy
from compute_ops.lifecycle import destroy as destroy_supported
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_an_absent_one_is_settled_by_a_later_destroy(installed_site: Site) -> None:
    pinned_instance(installed_site)
    policy = DestroyPolicy(DeleteBudget(2, 5), None, lambda _: None)
    answers = (SHOWN, SHOWN, DELETED, LISTING, LISTING, LISTING)
    session, wire = session_at(installed_site, *answers)
    with pytest.raises(AcknowledgedError, match="still listed"):
        destroy_supported(session, at(), answering("yes"), policy)
    assert len(wire.requests) == len(answers)
    again, later = session_at(installed_site, GONE, EMPTY, EMPTY)
    destroy_supported(again, at(), answering("yes"), policy)
    assert deletes(later.requests) == []
    assert deletions(installed_site) == (("instance", "9", "deleted"),)
    assert recorded(installed_site) == ()
    assert not slot_file(installed_site.bound.root).exists()


def test_another_account_sends_and_settles_nothing(installed_site: Site) -> None:
    adopted(installed_site.bound, "9", ResourceKind.INSTANCE)
    plan = installed_site.plan(3, 30)
    first = acknowledging(LIVE)
    seen = shown(installed_site)
    with pytest.raises(AcknowledgedError):
        destroy(first, installed_site.access, at(), seen, plan)
    other = replace(ACCOUNT, account_id="0002:other")
    owner = ScriptedOwner((ACCOUNT, other))
    access = replace(installed_site.access, verify=owner)
    crossed = replace(installed_site, access=access)
    port = acknowledging(ABSENT)
    with pytest.raises(StateError, match="account"):
        destroy(port, crossed.access, at(), shown(crossed), plan)
    assert (port.calls, saved(installed_site)) == ([], [("exhausted", "deleted", 3)])


def test_an_acknowledged_volume_delete_still_settles_at_once(
    installed_site: Site,
) -> None:
    adopted(installed_site.bound, "11", VOLUME)
    port = KindPort([LIVE], [ACK])
    seen = shown(installed_site, VOLUME, 11)
    plan = installed_site.plan()
    destroy(port, installed_site.access, at("11", VOLUME), seen, plan)
    assert [call[0] for call in port.calls] == ["look", "send"]
    assert installed_site.naps.waits == []
    assert deletions(installed_site) == (("volume", "11", "deleted"),)
