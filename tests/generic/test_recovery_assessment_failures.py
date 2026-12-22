#!/usr/bin/env python3
# Check outages and missing access block completion before any question.
"""Blockers take precedence over findings and name the provider."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from assessment_run_support import Operator, codes, disk, ports, shown, stranded
from recovery_permissions_support import gated
from report_inventory_rows import batch
from state_support import ACCOUNT

from compute_ops.core.recovery.assess_results import (
    RecoveryComplete,
    RecoveryPending,
    Stop,
)
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.recovery.resume_run import resume_recovery
from compute_ops.core.reports.inventory_results import Unavailable
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

if TYPE_CHECKING:
    from pathlib import Path


def test_an_outage_blocks_without_a_question_until_it_ends(tmp_path: Path) -> None:
    place, stored = stranded(tmp_path)
    operator = Operator(place.bound.root)
    script = shown(disks=(disk(stored.target.label),))
    down = ProviderFailure(FailureCause.NETWORK)
    script.instances = ProviderCallError(down, "down")
    blocked = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(blocked, RecoveryPending)
    assert (blocked.stop, operator.prompts) == (Stop.BLOCKED, [])
    assert codes(blocked.blockers) == [Code.INCOMPLETE_INVENTORY]
    assert codes(blocked.findings) == [Code.STRANDED_VOLUME]
    script.instances = batch()
    result = resume_recovery(place.bound.root, ports(operator, script))
    assert isinstance(result, RecoveryComplete)


@pytest.mark.parametrize(
    ("access", "code"),
    [
        ("unconfigured", Code.UNCONFIGURED_PROVIDER),
        ("unavailable", Code.PROVIDER_FAULT),
        ("mismatch", Code.PROVIDER_FAULT),
    ],
)
def test_missing_access_is_a_named_blocker(
    tmp_path: Path, access: str, code: Code
) -> None:
    place, _ = stranded(tmp_path)
    operator = Operator(place.bound.root)
    script = shown()
    script.proof = replace(ACCOUNT, account_id="other")
    used = ports(operator, script)
    if access == "unconfigured":
        used = replace(used, scopes=())
    elif access == "unavailable":
        failure = ProviderFailure(FailureCause.AUTH)
        used = replace(used, scopes=(Unavailable("vast", failure),))
    result = resume_recovery(place.bound.root, used)
    assert isinstance(result, RecoveryPending)
    assert code in codes(result.blockers)
    assert "vast" in result.reason
    assert operator.prompts == []
    assert gated(place)
