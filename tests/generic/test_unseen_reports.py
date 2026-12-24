#!/usr/bin/env python3
# Check how inventory reports name an instance the provider never showed.
"""It is never offered for forgetting, even from an incomplete listing."""

from typing import TYPE_CHECKING

import pytest
from destroy_records import instance
from destroy_support import site
from report_inventory_rows import batch
from report_inventory_support import Script
from report_issue_support import issues_for
from state_support import ACCOUNT

from compute_ops.core.reports.issues import IssueType
from compute_ops.core.reports.report_issue_command import issue_command
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path

    from report_inventory_support import Answer

    from compute_ops.providers.base.provider_inventory import InstanceInfo

DOWN = ProviderCallError(ProviderFailure(FailureCause.SERVER), "unavailable")


@pytest.mark.parametrize("listed", [batch(), DOWN])
def test_an_unlisted_unseen_instance_is_named_not_stale(
    tmp_path: Path, listed: Answer[InstanceInfo]
) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    script = Script("vast", ACCOUNT, listed, batch())
    found = issues_for(place.access.root, script)
    types = [item.type for item in found]
    assert IssueType.UNSEEN_INSTANCE in types
    assert IssueType.UNEXPECTED_DISAPPEARANCE not in types
    named = found[types.index(IssueType.UNSEEN_INSTANCE)]
    assert "may exist and be billing" in (named.action or "")
    assert issue_command(named, DEFAULT_TOOL_IDENTITY) is None
