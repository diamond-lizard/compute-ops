#!/usr/bin/env python3
# Check that a report built from a real inventory names unsighted providers.
"""Real state and service; only each provider's proof and listing are scripted."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from report_inventory_support import Script
from state_support import ACCOUNT, SECOND

from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.provider_failures import FailureCause, ProviderFailure

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from state_fixtures import Bound

    from compute_ops.core.reports.report_types import Report


def built(bound: Bound, *scripts: Script) -> Report:
    sources = tuple(script.source() for script in scripts)
    return build_report(bound.root, sources, DEFAULT_TOOL_IDENTITY)


@pytest.mark.parametrize("sighted", [True, False], ids=["sighted", "unproven"])
def test_only_an_unproven_key_is_named_and_exits_stay(
    installed_bound: Bound, *, sighted: bool
) -> None:
    proof = replace(ACCOUNT, sees_every_instance=sighted)
    found = built(installed_bound, Script("vast", proof))
    assert found.unsighted == (() if sighted else ("vast",))
    assert (found.status_exit, found.reconcile_exit) == (0, 0)


def test_unproven_keys_are_named_in_inventory_order(installed_bound: Bound) -> None:
    scripts = (
        Script("another", replace(SECOND, sees_every_instance=False)),
        Script("vast", replace(ACCOUNT, sees_every_instance=False)),
    )
    assert built(installed_bound, *scripts).unsighted == ("another", "vast")


def test_an_unverified_account_is_only_a_provider_error(
    installed_bound: Bound,
) -> None:
    script = Script("vast", ProviderFailure(FailureCause.AUTH))
    found = built(installed_bound, script)
    assert found.unsighted == ()
    assert found.provider_errors
