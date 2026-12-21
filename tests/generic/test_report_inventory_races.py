#!/usr/bin/env python3
# Check the local-evidence bracket around provider calls in an account inventory.
"""A concurrent commit refuses the whole result, even when a provider failed."""

from functools import partial
from typing import TYPE_CHECKING

import pytest
from installation_support import install
from observation_race_support import finish
from operation_support import start
from report_inventory_race import collect_racing
from report_inventory_rows import batch, inst
from report_inventory_support import Script
from resource_fixtures import adopted
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.inventory_results import Coverage
from compute_ops.core.reports.inventory_service import collect_inventory
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_probe import Liveness
from compute_ops.core.state.schema import StateError
from compute_ops.providers.base.identity import ResourceKind
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure
from compute_ops.providers.base.provider_outcomes import ProviderCallError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from state_fixtures import Bound


def test_a_commit_during_listing_refuses_despite_another_failure(
    installed_bound: Bound,
) -> None:
    error = ProviderCallError(ProviderFailure(FailureCause.SERVER), "unavailable")
    broken = Script("another", SECOND, error)
    racing = Script(
        "vast",
        ACCOUNT,
        batch(inst("vast", "1")),
        during=lambda: adopted(installed_bound, "0009", ResourceKind.INSTANCE),
    )
    sources = (broken.source(), racing.source())
    with pytest.raises(StateError, match="changed"):
        collect_inventory(installed_bound.root, sources)
    assert racing.calls == ["access", "instances"]


def test_a_completion_during_the_probe_is_seen_fresh(tmp_path: Path) -> None:
    install(tmp_path)
    script = Script("vast", ACCOUNT, batch(inst("vast", "1")))
    with writer(tmp_path) as owner:
        sent = start(owner)
        change = partial(finish, owner, sent, transfer=False)
        found = collect_racing(tmp_path, (script.source(),), change)
    (item,) = found.evidence.operations
    assert item.liveness is Liveness.TERMINAL
    assert item.work.outcome.disposition == "failed"
    assert found.providers[0].instances.coverage is Coverage.COMPLETE
    assert script.calls == ["access", "instances"]
