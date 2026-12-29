#!/usr/bin/env python3
# Check that only a listing settles an acknowledged instance delete, with make pytest.
"""Real state and the real loop; one send, one wait before each scripted listing."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from acknowledged_support import ABSENT, LIVE, SEND, UNKNOWN, acknowledging, saved
from destroy_ledger import deletions, recorded
from port_support import at
from resource_fixtures import adopted
from shown_support import shown

from compute_ops.core.destroy_resume_results import Status
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.destroy_verify import AcknowledgedError
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

NAPS = [2, 3, 5, 10, 20, 20, 30]

if TYPE_CHECKING:
    from acknowledged_support import Listings
    from destroy_support import Site

    from compute_ops.core.state.deletion_types import Presence


def run(place: Site, port: Listings, tries: int = 3) -> None:
    destroy(port, place.access, at(), shown(place), place.plan(tries, 30))


@pytest.fixture
def place(installed_site: Site) -> Site:
    adopted(installed_site.bound, "9", ResourceKind.INSTANCE)
    return installed_site


@pytest.mark.parametrize(
    "script", [[ABSENT], [LIVE, ABSENT], [UNKNOWN, ABSENT], [LIVE, UNKNOWN, ABSENT]]
)
def test_a_listing_without_it_settles_it(place: Site, script: list[Presence]) -> None:
    count = len(script)
    port = acknowledging(*script)
    run(place, port)
    assert (port.sends, port.reads, place.naps.waits) == ([SEND], count, NAPS[:count])
    assert (deletions(place), recorded(place)) == ((("instance", "9", "deleted"),), ())


@pytest.mark.parametrize(
    ("script", "status", "said"),
    [
        ([LIVE], Status.ACKNOWLEDGED, "still listed and may be billing"),
        ([UNKNOWN], Status.UNKNOWN, "existence is unknown"),
        ([UNKNOWN, LIVE, UNKNOWN], Status.ACKNOWLEDGED, "could last be read"),
    ],
)
def test_without_such_a_listing_the_record_stays(
    place: Site, script: list[Presence], status: Status, said: str
) -> None:
    port = acknowledging(*script)
    with pytest.raises(AcknowledgedError, match=said) as raised:
        run(place, port)
    assert raised.value.status is status
    assert "compute-ops destroy-instance vast:9" in str(raised.value)
    assert (port.sends, port.reads, place.naps.waits) == ([SEND], 7, NAPS)
    assert saved(place) == [("exhausted", "deleted", 3)]
    assert recorded(place) == (SEND,)


def test_the_acknowledgement_is_saved_before_the_first_wait(place: Site) -> None:
    found: list[list[tuple[str, str | None, int]]] = []
    plan = Plan(place.plan().confirmation, DeleteBudget(3, 30), lambda _: None)
    plan = replace(plan, sleep=lambda _: found.append(saved(place)))
    destroy(acknowledging(ABSENT), place.access, at(), shown(place), plan)
    assert found == [[("exhausted", "deleted", 3)]]


def test_a_new_destroy_has_its_own_budget_and_settles_both(place: Site) -> None:
    with pytest.raises(AcknowledgedError):
        run(place, acknowledging(LIVE))
    again = acknowledging(LIVE, ABSENT)
    run(place, again, tries=2)
    assert again.sends == [SEND]
    assert saved(place) == [("deleted", "deleted", 3), ("deleted", "deleted", 2)]
