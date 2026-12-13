"""Tests for what an operator is shown before something is destroyed."""

from vast_engine.destroy_preview import (
    UNCLAIMED,
    DestructionPreview,
    describe_preview,
    instance_preview,
    volume_preview,
)


def test_preview_shows_the_instance_runtime_and_cost() -> None:
    shown = describe_preview(instance_preview(4242, "worker", 0.4, 3.0))
    assert "instance 4242" in shown
    assert "worker" in shown
    assert "running for 3.0h" in shown
    assert "$1.20 so far" in shown
    assert "cannot be undone" in shown
    assert "may be interrupted" not in shown


def test_preview_warns_about_each_workload_on_the_selected_instance() -> None:
    work = {4242: ("batch-7", "report"), 4243: ("unrelated",)}
    preview = instance_preview(
        4242, "worker", 0.4, 3.0, running_work=lambda instance_id: work[instance_id]
    )
    shown = describe_preview(preview)
    assert "may be interrupted: batch-7" in shown
    assert "may be interrupted: report" in shown
    assert "unrelated" not in shown


def test_deleting_a_volume_warns_of_data_loss_and_names_the_machine() -> None:
    shown = describe_preview(volume_preview(9, "speakjump_ops_abc", 20))
    assert "volume 9" in shown
    assert "machine 20" in shown
    assert "permanently erases all its data" in shown


def test_an_unclaimed_heading_does_not_nest_parentheses() -> None:
    preview = DestructionPreview(what="volume 5", label=UNCLAIMED, detail="d")
    assert describe_preview(preview).startswith("About to destroy volume 5.\n")


def test_a_known_label_is_shown_exactly_once() -> None:
    preview = DestructionPreview(
        what="volume 5",
        label="speakjump_ops_v5",
        detail="d",
    )
    shown = describe_preview(preview)
    assert "(label speakjump_ops_v5)" in shown
    assert shown.count("label") == 1
