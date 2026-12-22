#!/usr/bin/env python3
# Classify live resources and pin files that no record explains.
"""Identified extras need acknowledgement; contradictory claims block."""

from dataclasses import replace
from typing import cast

from assessment_support import LABEL, PREFIX, RUNNING, installed, record
from report_inventory_rows import inst

from compute_ops.core.recovery.assess_classify import Verdict, classify
from compute_ops.core.recovery.assess_issues import issue_findings
from compute_ops.core.recovery.assess_types import Code
from compute_ops.core.reports.issues import Issue, IssueType
from compute_ops.core.state.release_evidence import (
    Release,
    ReleasedLabel,
    ReleaseReason,
)
from compute_ops.providers.base.identity import ResourceKind

OTHER = f"{PREFIX}_" + "cd" * 16


def test_an_unrecorded_labelled_resource_needs_acknowledgement() -> None:
    result = classify(installed(live=(replace(RUNNING, label=OTHER),)))
    assert result.verdict is Verdict.ACKNOWLEDGE
    (found,) = result.acknowledgements
    assert (found.code, found.ref) == (Code.UNRECORDED_RESOURCE, RUNNING.ref)


def test_a_late_arrival_is_identified_by_its_release() -> None:
    release = Release("a9", 2, ReleaseReason.QUIT)
    released = ReleasedLabel("vast", ResourceKind.INSTANCE, OTHER, release)
    live = (replace(RUNNING, label=OTHER),)
    (found,) = classify(installed(live=live, releases=(released,))).acknowledgements
    assert (found.code, found.attempt_id) == (Code.LATE_RESOURCE, "a9")


def test_a_second_resource_claiming_a_recorded_label_blocks() -> None:
    live = (replace(RUNNING, label=LABEL), replace(inst("vast", "78"), label=LABEL))
    result = classify(installed(records=(record(),), live=live))
    assert result.verdict is Verdict.BLOCKED
    (found,) = result.blockers
    assert found.code is Code.UNCERTAIN_OWNERSHIP
    assert found.ref == inst("vast", "78").ref


def test_a_recorded_target_with_another_label_blocks() -> None:
    live = (replace(RUNNING, label="renamed"),)
    (found,) = classify(installed(records=(record(),), live=live)).blockers
    assert (found.code, found.label) == (Code.UNCERTAIN_OWNERSHIP, "renamed")


def test_an_orphaned_host_key_needs_acknowledgement() -> None:
    (found,) = classify(installed(names=("stale-pin",))).acknowledgements
    assert (found.code, found.pin_name) == (Code.ORPHANED_HOST_KEY, "stale-pin")


def test_an_issue_without_a_disposition_blocks() -> None:
    future = Issue(cast("IssueType", "future_condition"), provider="vast")
    (found,) = issue_findings((future,))
    assert (found.code, found.detail) == (Code.UNCLASSIFIED, "future_condition")
