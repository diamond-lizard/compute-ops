#!/usr/bin/env python3
# Check an exact label match is saved past a candidate another attempt owns.
"""Real rentals and state; only provider answers are scripted."""

from typing import TYPE_CHECKING

import pytest
from candidate_claim_support import owner_of_77, stored
from claimed_rental_support import failed_elsewhere, unclear_77
from create_attempt_support import Lookup, Sender, exact, waiting
from creation_support import started
from destroy_resume_support import KindPort
from rental_later_recovery_support import lines
from resource_fixtures import adopted
from state_fixtures import viewed

from compute_ops.core.create_attempt import create_attempt
from compute_ops.core.create_attempt_types import Created
from compute_ops.core.deletion_port import Sent
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_recovery import recover_rentals
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.state.delete_evidence import Reply
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError
from compute_ops.core.state_access import StateAccess
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


@pytest.mark.parametrize("archived", [False, True])
def test_the_create_wait_saves_the_labelled_instance(
    installed_site: Site, *, archived: bool
) -> None:
    owner_of_77(installed_site, archived=archived)
    facts = ProviderFailure(FailureCause.UNREADABLE_RESPONSE, candidate_id="77")
    send = Sender([ProviderCallError(facts, "scripted damaged reply")])
    with started(installed_site.bound) as rental:
        outcome = create_attempt(rental, send, Lookup([exact("99")]), waiting()[0])
    assert isinstance(outcome, Created)
    saved = stored(installed_site.bound.root, rental.attempt.attempt_id)
    assert (saved.result_id, saved.candidate_id) == ("99", None)


@pytest.mark.parametrize("archived", [False, True])
def test_recovery_saves_it_and_still_cleans_up_the_other_rental(
    installed_site: Site, *, archived: bool
) -> None:
    owner_of_77(installed_site, archived=archived)
    bound = installed_site.bound
    failed_elsewhere(installed_site, "55")
    attempt_id = unclear_77(installed_site)
    port = KindPort([Presence.LIVE], [Sent(Reply.DELETED)] * 2)
    adapter = Adapter(Resolved(port, bound.account), Lookup([exact("99")]))
    ports = Ports(lambda _: adapter, lines, lambda _: None)
    access = StateAccess(bound.root, lambda: bound.account, lambda: 100)
    with writer(bound.root) as owner:
        recover_rentals(owner, access, ports)
    saved = stored(bound.root, attempt_id)
    assert (saved.result_id, saved.candidate_id) == ("99", None)
    assert port.sends == [("instance", "99"), ("instance", "55")]


def test_an_unclaimed_candidate_still_refuses_another_id(installed_site: Site) -> None:
    with started(installed_site.bound) as rental:
        rental.unclear("88")
        with pytest.raises(StateError, match="conflicts with the original attempt"):
            rental.confirm("99")
    saved = stored(installed_site.bound.root, rental.attempt.attempt_id)
    assert (saved.result_id, saved.candidate_id) == (None, "88")


def test_a_claimed_candidate_does_not_block_adopting_it(installed_site: Site) -> None:
    owner_of_77(installed_site)
    unclear_77(installed_site)
    adopted(installed_site.bound, "77", ResourceKind.INSTANCE)
    with viewed(installed_site.bound.root) as db:
        rows = db.execute("SELECT native_id FROM resource").fetchall()
    assert [row[0] for row in rows] == ["77"]
