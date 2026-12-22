#!/usr/bin/env python3
# Disclose a recorded resource that is listed again after it was confirmed gone.
"""The absence is a real observation; the record and its evidence are preserved."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, codes, disk, ports, shown, stranded
from destroy_records import instance
from destroy_recovery_support import restore
from destroy_support import site
from recovery_permissions_support import gated
from report_inventory_rows import inst
from resource_fixtures import absent, live
from state_fixtures import viewed

from compute_ops.core.recovery.assess_results import (
    RecoveryComplete,
    RecoveryPending,
)
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from report_inventory_support import Script

    from compute_ops.core.state.resources import Resource


def _gone(parent: Path, kind: ResourceKind) -> tuple[Site, Resource]:
    if kind is ResourceKind.VOLUME:
        place, found = stranded(parent)
    else:
        place = site(parent)
        found = instance(place)
        restore(place)
    absent(place.bound, live(found))
    return place, found


def _listed(found: Resource, label: str) -> Script:
    if found.target.kind is ResourceKind.VOLUME:
        return shown(disks=(disk(label),))
    return shown(replace(inst("vast", "9"), label=label))


@pytest.mark.parametrize("kind", list(ResourceKind))
def test_a_reappeared_record_is_acknowledged_as_surviving(
    tmp_path: Path, kind: ResourceKind
) -> None:
    place, found = _gone(tmp_path, kind)
    operator = Operator(place.bound.root)
    script = _listed(found, found.target.label)
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryComplete)
    (survivor,) = result.acknowledged
    assert (survivor.code, survivor.detail) == (Code.SURVIVING_TARGET, "reappeared")
    assert not survivor.may_take_effect
    with viewed(place.bound.root) as db:
        rows = db.execute(
            "SELECT count(*) FROM resource s JOIN attempt a USING (attempt_id) "
            "WHERE a.gone_at IS NOT NULL"
        ).fetchall()
    assert rows == [(1,)]


@pytest.mark.parametrize("kind", list(ResourceKind))
def test_a_renamed_reappearance_stays_an_ownership_blocker(
    tmp_path: Path, kind: ResourceKind
) -> None:
    place, found = _gone(tmp_path, kind)
    operator = Operator(place.bound.root)
    script = _listed(found, "renamed")
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryPending)
    assert Code.UNCERTAIN_OWNERSHIP in codes(result.blockers)
    assert Code.SURVIVING_TARGET not in codes(result.findings)
    assert operator.prompts == []
    assert gated(place)
