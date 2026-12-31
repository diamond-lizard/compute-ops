#!/usr/bin/env python3
# Check with make pytest what a delivery does when no name can be established.
"""Real state, writer and rental; the provider's calls and listings are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from create_attempt_support import LIMITED, LOST
from fake_access import nothing_recorded
from name_scripts import Listed, shown
from name_support import FREE_NAMES
from readiness_fakes import INSTANCE
from rent_delivery_support import Site, plan_of, ports_of
from rent_lifecycle_support import rows
from rental_selection_terms_support import ASK
from test_rent_delivery import deleter, go
from test_rent_delivery_recheck import SOLD

from compute_ops.core.name_choice import NameRefusedError
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path


def test_an_unreadable_listing_sends_and_records_nothing(tmp_path: Path) -> None:
    site = Site(parent=tmp_path, port=deleter())
    ports = replace(ports_of(site), names=Listed([LOST]).source())
    with pytest.raises(NameRefusedError, match="could not be read completely"):
        go(site, plan_of(site, ASK), ports)
    assert site.instance_orders == []
    assert nothing_recorded(site.access.root)


def test_a_refused_name_after_the_fresh_volume_removes_the_volume(
    tmp_path: Path,
) -> None:
    port = deleter()
    site = Site(parent=tmp_path, port=port)
    listed = Listed([LOST]).source()
    names = replace(listed, volumes=FREE_NAMES.volumes)
    done = go(site, plan_of(site), replace(ports_of(site), names=names))
    assert done.status is Status.FAILED
    assert "could not be read completely" in done.detail
    assert (len(site.volume_orders), site.instance_orders) == (1, [])
    assert port.sends == SOLD


def test_a_rate_retry_without_a_readable_listing_closes_the_create(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=deleter(), instances=[LIMITED, INSTANCE])
    script = Listed([shown(), LOST])
    ports = replace(ports_of(site), names=script.source())
    done = go(site, plan_of(site, ASK), ports)
    assert done.status is Status.REFUSED
    assert "could not be read completely" in done.detail
    assert (len(site.instance_orders), script.reads) == (1, 2)
    kept = "SELECT status FROM attempt UNION ALL SELECT status FROM history_attempt"
    assert rows(site.access.root, kept) == [("abandoned",)]


def test_a_rate_retry_takes_another_name_than_the_refused_one(
    tmp_path: Path,
) -> None:
    site = Site(parent=tmp_path, port=deleter(), instances=[LIMITED, INSTANCE])
    done = go(site, plan_of(site, ASK))
    assert done.status is Status.READY
    first, second = (order.attempt.label for order in site.instance_orders)
    assert first != second
    assert len(first) == len(second) == 20
