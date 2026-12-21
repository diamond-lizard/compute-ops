#!/usr/bin/env python3
# Check the charge assessment after recovery against real ledgers and a fake port.
"""Absences settle locally; live and unknown targets stay; nothing is ever sent."""

from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from destroy_ledger import deletions, recorded, try_outcomes
from destroy_resume_support import INSTANCE, VOLUME, KindPort, strand
from port_support import at

from compute_ops.core.rental_charge_review import assess
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.rental_charge_observe import Reader

RATE = Rate(Decimal("0.5"), "USD", "hour")


def test_live_and_unknown_are_both_assessed_without_sends(installed_site: Site) -> None:
    place = installed_site
    port = rc.pair(place)
    before = (deletions(place), try_outcomes(place))
    found = rc.assessed(place, rc.resolving(place, port))
    assert [(i.fact.kind, i.presence) for i in found.items] == [
        (INSTANCE, Presence.LIVE),
        (VOLUME, Presence.UNKNOWN),
    ]
    assert (port.sends, [call[0] for call in port.calls]) == ([], ["inventory"] * 2)
    assert (deletions(place), try_outcomes(place)) == before


@pytest.mark.parametrize(("prices", "rate"), [(lambda _: RATE, RATE), (rc.down, None)])
def test_only_a_live_target_is_priced_and_a_failed_read_is_unknown(
    installed_site: Site, prices: Reader, rate: Rate | None
) -> None:
    found = rc.scene(installed_site, prices)
    assert [(i.presence, i.rate) for i in found.items] == [
        (Presence.LIVE, rate),
        (Presence.UNKNOWN, None),
    ]


def test_a_target_proven_gone_leaves_nothing_to_ask(installed_site: Site) -> None:
    place = installed_site
    rc.exhaust(place, at("9", INSTANCE))
    port = KindPort([Presence.ABSENT])
    found = rc.assessed(place, rc.resolving(place, port))
    assert (found.items, found.scope.targets) == ((), frozenset())
    assert deletions(place) == (("instance", "9", "gone"),)
    assert recorded(place) == (("instance", "9"),)
    assert ([call[0] for call in port.calls], port.sends) == (["inventory"], [])


def test_live_with_a_pending_deletion_refuses_unchanged(installed_site: Site) -> None:
    place = installed_site
    strand(place, at("9", INSTANCE), tries=3)
    port = KindPort([Presence.LIVE])
    with pytest.raises(StateError, match="Resume the pending deletion"):
        rc.assessed(place, rc.resolving(place, port))
    assert (port.sends, deletions(place)) == ([], (("instance", "9", "pending"),))


@pytest.mark.parametrize("who", ["no-resolver", "resolver", "owner"])
def test_a_bad_account_fails_closed_unread(installed_site: Site, who: str) -> None:
    place = installed_site
    rc.exhaust(place, at("9", INSTANCE))
    port = KindPort([Presence.ABSENT])
    other = replace(place.bound.account, account_id="0002:other")
    resolve = rc.resolving(place, port, other if who == "resolver" else None)
    if who == "no-resolver":
        resolve = {"vast": None}.get
    if who == "owner":
        place = replace(place, access=replace(place.access, verify=lambda: other))
    with pytest.raises(StateError, match=r"(?i)account"):
        rc.assessed(place, resolve)
    assert (port.calls, deletions(place)) == ([], (("instance", "9", "exhausted"),))


def test_a_change_while_reading_refuses_before_settling(installed_site: Site) -> None:
    place = installed_site
    rc.exhaust(place, at("9", INSTANCE))
    with writer(place.access.root) as owner:
        port = rc.Racing(KindPort([Presence.ABSENT]), owner, place.bound)
        with pytest.raises(StateError, match="changed while the provider"):
            assess(owner, rc.request(place, rc.resolving(place, port)))
    assert deletions(place) == (("instance", "9", "exhausted"),)
