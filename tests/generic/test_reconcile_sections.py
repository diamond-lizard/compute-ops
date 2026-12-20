#!/usr/bin/env python3
# Check the report sections for unsettled, orphaned, stalled and running work.
"""Tests for the sections of the reconcile report beyond the account comparison."""

from payload_support import WORK, Found, payload

from compute_ops.core.reconcile_summary import summary_line
from compute_ops.providers.vast.reconcile_view import reconcile_markdown


def test_every_kind_of_disagreement_is_counted_in_the_summary() -> None:
    found = Found(
        unclear_attempts=["a-1"],
        orphaned_host_keys=["vast:9 (pin file 0000000000000001)"],
        interrupted=[WORK, WORK],
    )
    assert summary_line(payload(found)) == (
        "reconcile — 1 unclear creation attempt, 1 orphaned host-key record, "
        "2 interrupted operations"
    )


def test_orphaned_keys_are_listed_qualified_and_never_by_number() -> None:
    found = Found(orphaned_host_keys=["vast:9 (pin file 01)"])
    text = reconcile_markdown(payload(found))
    assert "orphaned host-key records: vast:9 (pin file 01)" in text


def test_interrupted_work_becomes_a_table_naming_its_stage_and_targets() -> None:
    text = reconcile_markdown(payload(Found(interrupted=[WORK])))
    assert text.startswith("reconcile — 1 interrupted operation")
    assert "interrupted operations: none" not in text
    assert "instance_create" in text
    assert "vast:9" in text


def test_running_work_is_shown_without_counting_as_a_disagreement() -> None:
    text = reconcile_markdown(payload(Found(active=[WORK])))
    first = text.splitlines()[0]
    assert first == (
        "reconcile — account and records agree; nothing is live; 1 operation running"
    )
    assert "active — running now, not an issue" in text
    assert "op-7" in text
