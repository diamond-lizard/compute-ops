"""Tests for what an operator is shown before something is destroyed."""

from compute_ops.core.destroy_preview import (
    UNCLAIMED,
    DestructionPreview,
    describe_preview,
)
from compute_ops.core.preview_local import Recorded
from compute_ops.core.state.transactions import Stamp
from compute_ops.providers.base.identity import ResourceId, ResourceKind


def test_preview_shows_what_it_is_the_label_and_that_it_is_final() -> None:
    preview = DestructionPreview(
        what="instance 4242", label="worker", detail="running for 3.0h"
    )
    shown = describe_preview(preview)
    assert "instance 4242" in shown
    assert "(label worker)" in shown
    assert "running for 3.0h" in shown
    assert "cannot be undone" in shown
    assert "may be interrupted" not in shown


def test_preview_warns_about_each_workload_on_the_selected_instance() -> None:
    preview = DestructionPreview(
        what="instance 4242",
        label="worker",
        detail="d",
        work_in_progress=("batch-7", "report"),
    )
    shown = describe_preview(preview)
    assert "may be interrupted: batch-7" in shown
    assert "may be interrupted: report" in shown


def test_an_unclaimed_heading_does_not_nest_parentheses() -> None:
    preview = DestructionPreview(what="volume 5", label=UNCLAIMED, detail="d")
    assert describe_preview(preview).startswith("About to destroy volume 5.\n")


def test_a_known_label_is_shown_exactly_once() -> None:
    preview = DestructionPreview(
        what="volume 5",
        label="compute_ops_v5",
        detail="d",
    )
    shown = describe_preview(preview)
    assert "(label compute_ops_v5)" in shown
    assert shown.count("label") == 1


def test_a_later_rental_resuming_the_deletion_is_always_disclosed() -> None:
    preview = DestructionPreview(what="volume 5", label=UNCLAIMED, detail="d")
    shown = describe_preview(preview)
    assert "resumes this deletion automatically, without asking again" in shown
    assert "may be interrupted" not in shown


def test_the_qualified_target_is_shown_exactly_as_it_was_read() -> None:
    seen = Recorded(
        Stamp("install", 3),
        None,
        None,
        ResourceId("vast", "pod_east:12"),
        ResourceKind.INSTANCE,
        "0001:owner",
    )
    preview = DestructionPreview(
        what="instance pod_east:12", label=UNCLAIMED, detail="d", read=seen
    )
    assert "Target: instance vast:pod_east:12" in describe_preview(preview)
