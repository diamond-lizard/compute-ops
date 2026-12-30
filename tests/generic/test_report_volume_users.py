#!/usr/bin/env python3
# Check a status report never calls a volume unused under a restricted key.
"""The real report collection runs over scripted provider sources."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from report_inventory_rows import batch, vol
from report_inventory_support import Script
from state_support import ACCOUNT

from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.providers.base.identity import ResourceId

if TYPE_CHECKING:
    from state_fixtures import Bound

pytest_plugins = ("installed_fixtures",)

USERS = (ResourceId("vast", "5"),)


@pytest.mark.parametrize(("sighted", "unused"), [(True, ()), (False, None)])
def test_only_a_key_seeing_every_instance_reports_a_volume_unused(
    installed_bound: Bound,
    unused: tuple[ResourceId, ...] | None,
    *,
    sighted: bool,
) -> None:
    proof = replace(ACCOUNT, sees_every_instance=sighted)
    rows = [
        replace(vol("vast", str(number)), attached_instances=held)
        for number, held in enumerate(((), USERS, None), start=1)
    ]
    script = Script("vast", proof, volumes=batch(*rows))
    (vast,) = collect_inventory(installed_bound.root, (script.source(),)).providers
    held_now = [row.attached_instances for row in vast.volumes.rows]
    assert held_now == [unused, USERS, None]
