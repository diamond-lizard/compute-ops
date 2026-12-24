#!/usr/bin/env python3
# Check settled deletions and a pending volume deletion.
"""Real state throughout; only provider answers are scripted, with make pytest."""

from typing import TYPE_CHECKING

import pytest
import rental_charge_support as rc
from acknowledged_support import ABSENT, LIVE, acknowledging
from destroy_resume_support import VOLUME, KindPort, strand
from port_support import at
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import issues_for
from resource_fixtures import adopted
from shown_support import shown

from compute_ops.core.destroy_run import destroy
from compute_ops.core.reports.report_issue_command import issue_command
from compute_ops.core.state.schema import StateError
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site


def test_a_settled_deletion_does_not_speak_for_a_returned_instance(
    installed_site: Site,
) -> None:
    place, bound = installed_site, installed_site.bound
    adopted(bound, "9", ResourceKind.INSTANCE)
    destroy(acknowledging(ABSENT), place.access, at(), shown(place), place.plan())
    adopted(bound, "9", ResourceKind.INSTANCE, at=200)
    found = issues_for(bound.root, Script("vast", bound.account, batch()))
    assert found
    for item in found:
        command = issue_command(item, DEFAULT_TOOL_IDENTITY)
        assert command is None or command[1] != "destroy-instance"
        assert item.stage != "delete_acknowledged"


def test_a_pending_volume_deletion_says_to_run_the_rental_again(
    installed_site: Site,
) -> None:
    place = installed_site
    strand(place, at("11", VOLUME))
    port = KindPort([LIVE])
    with pytest.raises(StateError, match="run the rental again"):
        rc.assessed(place, rc.resolving(place, port))
    assert port.sends == []
