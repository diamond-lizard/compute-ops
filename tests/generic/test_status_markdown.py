"""Tests for the human-facing rendering of the status listing."""

from payload_support import WORK

from compute_ops.core.reconcile_types import ResourceView
from compute_ops.providers.base.identity import ResourceId, ResourceKind
from compute_ops.providers.vast.status_render import status_markdown

LONG_LABEL = "compute_ops_" + "ab12cd34" * 5
INSTANCE = ResourceView(ResourceKind.INSTANCE, LONG_LABEL, ResourceId("vast", "9"), 6)
ROW = {
    "label": LONG_LABEL,
    "machine_id": 6,
    "price_per_hour": 0.3,
    "cost_estimate": "2.0h at $0.300/hour, about $0.60 so far",
    "reach": "ssh -i /keys/to the machine -p 100 root@proxy",
    "fetch": "scp -i /keys/to the machine proxy:/runs/a.wav .",
}


def test_one_instance_renders_a_table_then_only_its_reach_command() -> None:
    text = status_markdown([INSTANCE], [ROW])
    assert text.startswith("status — 1 live resource")
    assert "| instance" in text
    assert "| 9 " in text
    assert "$0.300/h" in text
    assert "$0.60 so far" in text
    assert "reach:" in text
    assert "instance 9:" in text
    assert "\n  ssh -i /keys/to the machine -p 100 root@proxy" in text
    assert "scp " not in text


def test_labels_are_never_truncated() -> None:
    text = status_markdown([INSTANCE], [ROW])
    assert LONG_LABEL in text


def test_a_volume_row_shows_neither_price_nor_commands() -> None:
    view = ResourceView(
        ResourceKind.VOLUME, "compute_ops_v1", ResourceId("vast", "55"), 1
    )
    row = {"label": "compute_ops_v1", "machine_id": 1}
    text = status_markdown([view], [row])
    assert "| volume" in text
    assert "- |" in text
    assert "reach:" not in text


def test_nothing_live_is_one_honest_line() -> None:
    assert status_markdown([], []) == "status — nothing is live"


def test_running_work_is_listed_beneath_the_resources_as_no_issue() -> None:
    text = status_markdown([INSTANCE], [ROW], [WORK])
    assert text.startswith("status — 1 live resource")
    assert "active — running now, not an issue" in text
    assert "instance_create" in text


def test_running_work_is_shown_even_when_nothing_is_live() -> None:
    text = status_markdown([], [], [WORK])
    assert text.startswith("status — nothing is live")
    assert "op-7" in text
