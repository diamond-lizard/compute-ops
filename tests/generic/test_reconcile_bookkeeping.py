"""Tests for what reconciliation says about this tool's own bookkeeping."""

from typing import TYPE_CHECKING

from attempt_support import POLICY
from rental_fixtures import running
from report_support import OURS, client_for, listed
from resource_fixtures import adopted

from compute_ops.core.reconcile_types import describe, exit_status, is_settled
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.reconcile import reconcile

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

NINE = ResourceId("vast", "9")


def test_an_attempt_this_tool_cannot_vouch_for_is_reported(
    installed_site: Site,
) -> None:
    place = installed_site
    with running(place.bound, POLICY) as run:
        run.unclear()
        run.finish()
        sent = run.attempt.attempt_id
    result = reconcile(client_for([]), place.access)
    assert [a.attempt_id for a in result.unclear_attempts] == [sent]
    assert result.interrupted == ()
    assert exit_status(result) == 4


def test_work_running_now_is_shown_and_is_not_an_issue(installed_site: Site) -> None:
    place = installed_site
    with running(place.bound, POLICY) as run:
        mine = listed(9, run.attempt.label)
        result = reconcile(client_for([mine]), place.access)
        sent = run.attempt.attempt_id
    assert [(w.attempts, w.provider) for w in result.active] == [((sent,), "vast")]
    assert result.unattributable == ()
    assert [view.ref for view in result.live] == [NINE]
    assert is_settled(result)
    assert exit_status(result) == 0


def test_running_work_excuses_only_the_resource_it_is_creating(
    installed_site: Site,
) -> None:
    place = installed_site
    with running(place.bound, POLICY) as run:
        rows = [listed(9, run.attempt.label), listed(10)]
        result = reconcile(client_for(rows), place.access)
    assert [view.ref for view in result.unattributable] == [ResourceId("vast", "10")]
    assert exit_status(result) == 4


def test_work_that_stopped_unfinished_is_an_issue_of_its_own(
    installed_site: Site,
) -> None:
    place = installed_site
    with running(place.bound, POLICY) as run:
        run.confirm("9")
        run.finish()
        sent = run.attempt.attempt_id
    result = reconcile(client_for([listed(9)]), place.access)
    assert [(w.attempts, w.targets) for w in result.interrupted] == [
        ((sent,), ("vast:9",))
    ]
    assert result.unclear_attempts == ()
    assert result.active == ()
    assert exit_status(result) == 4


def test_a_volume_is_reported_with_the_machine_the_account_names(
    installed_site: Site,
) -> None:
    place = installed_site
    disk = adopted(place.bound, "9", ResourceKind.VOLUME)
    gone = reconcile(client_for([]), place.access)
    assert describe(gone.vanished[0]) == (
        f"volume 9 (label {disk.target.label}, machine not known)"
    )
    kept = reconcile(
        client_for([], [{"id": 9, "machine_id": 11, "name": OURS}]), place.access
    )
    assert [(v.ref, v.machine_id) for v in kept.live] == [(NINE, 11)]
    assert kept.vanished == kept.unattributable == ()
