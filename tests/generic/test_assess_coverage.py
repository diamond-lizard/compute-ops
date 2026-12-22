#!/usr/bin/env python3
# Require configured, verified and complete coverage of every evidenced provider.
"""A foreign resource is never a finding by itself."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from assessment_support import DISK, STORAGE, installed, record
from report_inventory_rows import inst

from compute_ops.core.recovery.assess_classify import Verdict, classify
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.reports.inventory_results import Coverage, Fault, Reason
from compute_ops.core.state.operation_outcome import Outcome
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from compute_ops.core.recovery.assess_types import Installed
    from compute_ops.core.reports.inventory_results import ProviderInventory
    from compute_ops.core.state.resources import Resource


def listing_as(snapshot: Installed, provider: ProviderInventory) -> Installed:
    return replace(
        snapshot, inventory=replace(snapshot.inventory, providers=(provider,))
    )


def test_a_foreign_only_inventory_is_clean() -> None:
    foreign = replace(inst("vast", "5"), label="someone_else")
    result = classify(installed(live=(foreign,)))
    assert result.verdict is Verdict.CLEAN
    assert result.accounts == (("vast", "account-1"),)


def test_an_evidenced_provider_cannot_be_dropped_from_configuration() -> None:
    snapshot = replace(installed(), configured=frozenset())
    (found,) = classify(snapshot).blockers
    assert (found.code, found.provider) == (Code.UNCONFIGURED_PROVIDER, "vast")


def test_a_configured_provider_without_a_listing_blocks() -> None:
    snapshot = replace(installed(), configured=frozenset({"vast", "other"}))
    (found,) = classify(snapshot).blockers
    assert (found.code, found.provider) == (Code.UNLISTED_PROVIDER, "other")


@pytest.mark.parametrize("coverage", [Coverage.PARTIAL, Coverage.FAILED])
def test_an_incomplete_listing_blocks_each_kind(coverage: Coverage) -> None:
    result = classify(installed(coverage=coverage))
    assert result.verdict is Verdict.BLOCKED
    assert {(f.code, f.kind) for f in result.blockers} == {
        (Code.INCOMPLETE_INVENTORY, kind) for kind in ResourceKind
    }


def test_an_account_fault_blocks_with_its_reason() -> None:
    snapshot = installed()
    (provider,) = snapshot.inventory.providers
    faulted = replace(provider, account=None, fault=Fault(Reason.ACCOUNT_MISMATCH))
    result = classify(listing_as(snapshot, faulted))
    (found,) = result.blockers
    assert (found.code, found.detail) == (Code.PROVIDER_FAULT, "account_mismatch")
    assert result.accounts == ()


@pytest.mark.parametrize("used", [False, True])
def test_an_unlistable_kind_matters_only_once_used(*, used: bool) -> None:
    records: tuple[Resource, ...] = (record(DISK),) if used else ()
    snapshot = installed(records=records, live=(STORAGE,) if used else ())
    (provider,) = snapshot.inventory.providers
    unsupported = replace(provider.volumes, coverage=Coverage.UNSUPPORTED, rows=())
    changed = listing_as(snapshot, replace(provider, volumes=unsupported))
    expected = Verdict.BLOCKED if used else Verdict.CLEAN
    assert classify(changed).verdict is expected


def test_a_provider_known_only_from_archived_work_is_required() -> None:
    snapshot = installed()
    old = Outcome("op-0", "other", "previous", "rental", "done", "successful", 1)
    evidence = replace(snapshot.inventory.evidence, archived=(old,))
    inventory = replace(snapshot.inventory, evidence=evidence)
    (found,) = classify(replace(snapshot, inventory=inventory)).blockers
    assert (found.code, found.provider) == (Code.UNCONFIGURED_PROVIDER, "other")


def test_a_retired_volume_makes_its_provider_required() -> None:
    elsewhere = frozenset({ResourceId("other", "3")})
    result = classify(replace(installed(), retired_volumes=elsewhere))
    assert {(f.code, f.provider) for f in result.blockers} == {
        (Code.UNCONFIGURED_PROVIDER, "other"),
        (Code.UNVERIFIED_TARGET, "other"),
    }
