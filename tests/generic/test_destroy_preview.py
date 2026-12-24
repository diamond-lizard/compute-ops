"""Tests for what an operator is shown before something is destroyed."""

from compute_ops.core.destroy_preview import (
    UNCLAIMED,
    DestructionPreview,
    describe_preview,
)
from compute_ops.core.destroy_recovery_preview import Progress
from compute_ops.core.preview_record import Recorded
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


def read_for(
    progress: Progress | None = None,
    recovery: Stamp | None = None,
    native: str = "9",
) -> DestructionPreview:
    """Return a preview of instance 9 read with this progress and recovery."""
    seen = Recorded(
        Stamp("install", 3),
        None,
        None,
        ResourceId("vast", native),
        ResourceKind.INSTANCE,
        "0001:owner",
        recovery,
        progress,
    )
    return DestructionPreview(what="instance 9", label=UNCLAIMED, detail="d", read=seen)


def test_the_qualified_target_is_shown_exactly_as_it_was_read() -> None:
    shown = describe_preview(read_for(native="pod_east:12"))
    assert "Target: instance vast:pod_east:12" in shown


def test_a_resumed_preview_shows_what_was_spent_and_what_is_uncertain() -> None:
    shown = describe_preview(read_for(Progress(3, 2, 1, in_flight=True)))
    assert "2 of 3 tries used, 1 remaining" in shown
    assert "1 earlier send(s) have an uncertain outcome" in shown
    assert "interrupted before its outcome was known" in shown
    idle = Progress(max_tries=3, spent=0, uncertain=0, in_flight=False)
    assert "Earlier sends" not in describe_preview(read_for(idle))
    spent = describe_preview(read_for(Progress(2, 2, 2, in_flight=False)))
    assert "No tries remain, so agreeing sends nothing more" in spent


def test_recovery_never_promises_that_a_rental_will_resume_the_deletion() -> None:
    shown = describe_preview(read_for(recovery=Stamp("install", 3)))
    assert "A later rental resumes" not in shown
    assert "never resumes this deletion; repeat this command" in shown
