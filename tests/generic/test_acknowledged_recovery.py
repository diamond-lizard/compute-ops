#!/usr/bin/env python3
# Check an unconfirmed acknowledgement across backup, restore, recovery and forget.
"""Real backup, gate and recovery on real state, with make pytest."""

from typing import TYPE_CHECKING

import pytest
from acknowledged_support import LIVE, acknowledging
from assessment_run_support import Operator, ports
from assessment_run_support import shown as listing
from destroy_answers import EMPTY, GONE, deletes
from destroy_ledger import deletions, recorded
from destroy_recovery_support import restore
from library_api_support import answering, session_at
from pin_support import fingerprints
from port_support import at
from report_issue_support import seen_instance
from resource_fixtures import adopted
from shown_support import shown
from state_fixtures import viewed

from compute_ops.core.destroy_run import destroy
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.recovery.assess_results import RecoveryComplete
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.backup import backup_state
from compute_ops.lifecycle import DeleteBudget, DestroyPolicy
from compute_ops.lifecycle import destroy as destroy_supported
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

POLICY = DestroyPolicy(DeleteBudget(2, 5), None, lambda _: None)


def left_listed(place: Site) -> str:
    """Acknowledge instance 9's delete, leave it listed and return its label."""
    # A manual record: a rental's unready instance would block the recovery itself.
    label = adopted(place.bound, "9", ResourceKind.INSTANCE).target.label
    with pytest.raises(AcknowledgedError):
        destroy(acknowledging(LIVE), place.access, at(), shown(place), place.plan())
    return label


@pytest.mark.parametrize(
    ("listed", "detail"),
    [(True, "delete_acknowledged"), (False, "after_destroy")],
)
def test_recovery_of_a_backed_up_acknowledgement(
    installed_site: Site, detail: str, *, listed: bool
) -> None:
    place = installed_site
    label = left_listed(place)
    backup_state(place.bound.root, fingerprints)
    restore(place)
    rows = (seen_instance("9", label),) if listed else ()
    operator = Operator(place.bound.root)
    result = resume_recovery(place.bound.root, ports(operator, listing(*rows)))
    assert isinstance(result, RecoveryComplete)
    assert [found.detail for found in result.acknowledged] == [detail]


def test_an_absent_one_is_closed_while_recovery_is_pending(
    installed_site: Site,
) -> None:
    place = installed_site
    left_listed(place)
    restore(place)
    session, wire = session_at(place, GONE, EMPTY, EMPTY)
    destroy_supported(session, at(), answering("yes"), POLICY)
    assert deletes(wire.requests) == []
    assert recorded(place) == ()
    with viewed(place.bound.root) as db:
        rows = db.execute(
            "SELECT disposition FROM operation WHERE purpose = ?", ("destruction",)
        )
        assert rows.fetchall() == [("failed",)]
    assert deletions(place) == (("instance", "9", "exhausted"),)
