#!/usr/bin/env python3
# Check that anything short of a trusted, literal connection is refused.
"""Every refusal is judged against real pin state, never against a stand-in."""

from pathlib import Path

import pytest
from checked_support import kept_pin
from common_report_support import volume
from inventory_support import report_on
from report_inventory_rows import batch
from report_inventory_support import Script
from retrieval_support import pinned

from compute_ops.ansible import InventoryRefusedError, extra_vars
from compute_ops.core.reports.report_service import build_report
from compute_ops.core.tool_identity import DEFAULT_TOOL_IDENTITY
from compute_ops.providers.base.identity import ResourceId


@pytest.mark.parametrize("stage", ["none", "pending", "usable"])
def test_missing_or_unusable_evidence_is_refused(tmp_path: Path, stage: str) -> None:
    held = pinned(tmp_path, stage)
    with pytest.raises(InventoryRefusedError):
        extra_vars(report_on(held), held.identity)


def test_a_pin_carried_from_a_restore_is_refused(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=True)
    with pytest.raises(InventoryRefusedError):
        extra_vars(report_on(held), held.identity)


@pytest.mark.parametrize(
    "asked", [ResourceId("vast", "10"), ResourceId("other", "9")], ids=str
)
def test_only_the_exact_qualified_identity_is_accepted(
    tmp_path: Path, asked: ResourceId
) -> None:
    held = kept_pin(tmp_path, carried=False)
    with pytest.raises(InventoryRefusedError):
        extra_vars(report_on(held), asked)


def test_a_foreign_instance_is_refused(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    with pytest.raises(InventoryRefusedError):
        extra_vars(report_on(held, label="someone-else"), held.identity)


def test_a_volume_with_the_same_identifier_is_refused(tmp_path: Path) -> None:
    held = kept_pin(tmp_path, carried=False)
    listed = volume("9", held.instance.target.label)
    script = Script("vast", held.bound.account, volumes=batch(listed))
    tool = DEFAULT_TOOL_IDENTITY
    report = build_report(held.bound.root, (script.source(),), tool)
    with pytest.raises(InventoryRefusedError):
        extra_vars(report, held.identity)


@pytest.mark.parametrize(
    "key", ["keys/id", "/keys/%h", "/keys/${HOME}", "/keys/{{ x }}", "/keys/id "]
)
def test_a_key_path_that_would_be_reinterpreted_is_refused(
    tmp_path: Path, key: str
) -> None:
    held = kept_pin(tmp_path, carried=False)
    with pytest.raises(InventoryRefusedError):
        extra_vars(report_on(held, Path(key)), held.identity)
