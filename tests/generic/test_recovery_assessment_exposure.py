#!/usr/bin/env python3
# Check completion discloses retired delete risk without clearing it.
"""Acknowledgement neither cancels a sent request nor settles an instruction."""

from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, codes, disk, ports, shown
from destroy_recovery_support import restore
from destroy_support import site
from recovery_execution_support import approve
from recovery_permissions_support import interrupted
from resource_fixtures import adopted, live
from state_fixtures import viewed

from compute_ops.core.recovery.assess_results import RecoveryComplete
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path


@pytest.mark.parametrize("sent", [False, True])
def test_a_retired_delete_is_disclosed_and_kept(tmp_path: Path, *, sent: bool) -> None:
    place = site(tmp_path)
    recorded = adopted(place.bound, "11", ResourceKind.VOLUME)
    if sent:
        interrupted(place, recorded, last=True)
    else:
        with writer(place.bound.root) as owner:
            approve(owner, live(recorded))
    restore(place)
    operator = Operator(place.bound.root)
    script = shown(disks=(disk(recorded.target.label),))
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryComplete)
    assert codes(result.acknowledged) == [Code.SURVIVING_TARGET]
    assert result.acknowledged[0].may_take_effect is sent
    with viewed(place.bound.root) as db:
        rows = db.execute(
            "SELECT count(*) FROM deletion "
            "WHERE retired_at IS NOT NULL AND resolved_at IS NULL"
        ).fetchall()
    assert rows == [(1,)]
