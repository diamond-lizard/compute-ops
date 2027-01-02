#!/usr/bin/env python3
# Check what a rent names to do about a create it leaves unresolved, with make pytest.
"""One line, and no delete of anything which nothing has identified."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LOST, Lookup, failed
from readiness_fakes import VOLUME
from rent_delivery_support import Site, plan_of
from rent_next_step_support import READS, left_over, said, step, steps
from test_rent_delivery import deleter, go

from compute_ops.core.state.resources import Target
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause
from compute_ops.providers.base.provider_observation import Inconclusive

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize(
    "seen", [Inconclusive.FAILED_READ, Inconclusive.AMBIGUOUS_MATCH]
)
def test_an_inconclusive_lookup_names_the_next_step(
    tmp_path: Path, seen: Inconclusive
) -> None:
    found = Lookup([seen])
    site = Site(parent=tmp_path, port=deleter(), instances=[LOST], lookup=found)
    text = said(site, go(site, plan_of(site)))
    assert steps(text) == [step(site)]
    assert "destroy-instance" not in text


@pytest.mark.parametrize("stop", [RuntimeError("scripted"), KeyboardInterrupt()])
def test_a_create_cut_short_names_the_next_step(
    tmp_path: Path, stop: BaseException
) -> None:
    site = Site(parent=tmp_path, port=deleter(), instances=[stop])
    text = said(site, go(site, plan_of(site)))
    assert steps(text) == [step(site)]
    assert "destroy-instance" not in text


def test_an_unresolved_volume_create_names_the_next_step(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=deleter())
    site.volumes = [failed(FailureCause.RATE_LIMIT), VOLUME]
    text = said(site, go(site, plan_of(site)))
    sent = site.volume_orders[0].attempt
    expected = (
        "Next step: check your volumes in the Vast console, which may not show "
        f"label {sent.label}. {READS} For the volume creation of attempt "
        f"{sent.attempt_id}: 'compute-ops forget --rental-attempt {sent.attempt_id}' "
        "releases it after you have checked the listed volumes; it may still exist "
        "and bill"
    )
    assert steps(text) == [expected]


def test_a_volume_left_over_by_cleanup_names_the_next_step(tmp_path: Path) -> None:
    site, delivery = left_over(tmp_path)
    assert steps(said(site, delivery)) == [step(site)]


def test_a_late_match_names_the_command_which_removes_it(tmp_path: Path) -> None:
    site, delivery = left_over(tmp_path)
    assert delivery.cleanup is not None
    label = site.instance_orders[0].attempt.label
    late = Target(ResourceId("vast", "77"), ResourceKind.INSTANCE, label)
    cleanup = replace(delivery.cleanup, late=late)
    removal = (
        " To remove instance vast:77, listed with that label, run "
        "`compute-ops destroy-instance vast:77`."
    )
    text = said(site, replace(delivery, cleanup=cleanup))
    assert steps(text) == [step(site, removal)]


def test_unreadable_state_names_no_release_command(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=deleter(), instances=[KeyboardInterrupt()])
    delivery = go(site, plan_of(site))
    (site.access.root / "active").rename(site.access.root / "aside")
    (line,) = steps(said(site, delivery))
    assert site.instance_orders[0].attempt.label in line
    assert "so it names no release command" in line
    assert "forget" not in line


def test_a_ticketed_exit_is_not_given_a_second_step(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=deleter(), instances=[LOST])
    delivery = go(site, plan_of(site))
    assert delivery.cleanup is not None
    assert delivery.cleanup.ticket is not None
    text = said(site, delivery)
    assert steps(text) == []
    assert text.count("forget --rental-attempt") == 1
