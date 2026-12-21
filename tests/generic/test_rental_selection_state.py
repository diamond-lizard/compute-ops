#!/usr/bin/env python3
# Check selection's durable local guards against real state, with make pytest.
"""Risk, ownership and fresh-origin facts come from state, never from a label."""

from dataclasses import replace
from typing import TYPE_CHECKING

from installation_support import restore_copy
from rental_selection_market_support import NEW, USE, Market, selection_ports
from rental_selection_state_support import (
    CREATED,
    fresh_run,
    installed,
    same_id_instance,
    tool_volume,
    uncertain_delete,
    warnings_of,
)
from rental_selection_support import EXISTING, capacity, mounted, volume
from rental_selection_terms_support import ASK, FakeVolumes, refusal

from compute_ops.core.rental_selection import select_rental
from compute_ops.core.rental_selection_types import PreparedRental, Refusal
from compute_ops.core.state.rental import MountLevel
from compute_ops.core.state.snapshots import local_evidence
from compute_ops.providers.base.provider_observation import ExactMatch

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_selection_capacity import Confirmed
    from compute_ops.core.state_access import StateAccess

FRESH = replace(NEW, new_volume_gb=8)
OFFER = capacity(handle="capacity:01", requested_gb=8)


def test_a_foreign_volume_warns_and_a_tool_volume_does_not(tmp_path: Path) -> None:
    access, bound = installed(tmp_path)
    same_id_instance(bound)
    assert len(warnings_of(access, FakeVolumes())) == 2
    label = tool_volume(bound).target.label
    assert warnings_of(access, FakeVolumes(seen=ExactMatch(volume(label=label)))) == ()


def test_the_recorded_policy_promises_the_strongest_level(tmp_path: Path) -> None:
    access, _ = installed(tmp_path)
    weak = replace(USE, policy=mounted(MountLevel.ATTACHMENT, EXISTING))
    prepared = select_rental(access, selection_ports(Market(), FakeVolumes()), weak)
    assert prepared.policy == mounted(MountLevel.EXACT, EXISTING)


def test_a_possibly_deleted_volume_is_refused(tmp_path: Path) -> None:
    access, bound = installed(tmp_path)
    uncertain_delete(bound, tool_volume(bound))
    ports = selection_ports(Market(), FakeVolumes())
    assert refusal(lambda: select_rental(access, ports, USE)) is Refusal.VOLUME


def test_a_volume_reserved_by_an_open_rental_cannot_be_reused(tmp_path: Path) -> None:
    access, bound = installed(tmp_path)
    request = replace(ASK, policy=mounted(existing=CREATED))
    with fresh_run(bound) as (_, label):
        seen = FakeVolumes(seen=ExactMatch(volume(ref=CREATED, label=label)))
        ports = selection_ports(Market(), seen)
        assert refusal(lambda: select_rental(access, ports, request)) is Refusal.VOLUME


def reselect(
    access: StateAccess, accepted: PreparedRental, confirmed: Confirmed, label: str
) -> PreparedRental:
    seen = ExactMatch(volume(ref=CREATED, label=label))
    ports = selection_ports(Market(), FakeVolumes(offered=OFFER, seen=seen))
    return select_rental(access, ports, FRESH, accepted=accepted, fresh=confirmed)


def test_only_the_runs_own_confirmed_volume_may_be_attached(tmp_path: Path) -> None:
    access, bound = installed(tmp_path)
    first = selection_ports(Market(), FakeVolumes(offered=OFFER))
    with fresh_run(bound) as (confirmed, label):
        accepted = select_rental(access, first, FRESH)
        done = reselect(access, accepted, confirmed, label)
        assert done.volume is not None
        assert (done.volume.attach, done.volume.warnings) == (CREATED, ())
        other = replace(confirmed, rental_id="0" * 32)
        assert (
            refusal(lambda: reselect(access, accepted, other, label)) is Refusal.VOLUME
        )
        wrong = refusal(lambda: reselect(access, accepted, confirmed, label + "x"))
        assert wrong is Refusal.VOLUME


def test_selection_refuses_while_recovery_is_pending(tmp_path: Path) -> None:
    access, bound = installed(tmp_path)
    restore_copy(bound.root, local_evidence(bound.root).observed)
    market = Market()
    ports = selection_ports(market)
    assert refusal(lambda: select_rental(access, ports, ASK)) is Refusal.STATE
    assert market.calls == []
