"""A status listing shows labels whole and active work as work, not as an issue."""

from common_render_rows import instance_row
from common_render_support import Parts, decoded, report
from common_render_text_support import markdown, table_rows

from compute_ops.core.reports.report_operation_types import (
    OperationRow,
    OperationTarget,
)
from compute_ops.providers.base.identity import ResourceId, ResourceKind

LONG_LABEL = "compute_ops_" + "ab12cd34" * 5
WORK = OperationRow(
    op_id="op-7",
    provider="vast",
    purpose="create",
    stage="instance_create",
    attempts=("a-1",),
    targets=(OperationTarget(ResourceKind.INSTANCE, ResourceId("vast", "9")),),
)


def test_a_long_label_is_never_truncated_in_either_form() -> None:
    found = report(Parts(resources=(instance_row(label=LONG_LABEL),)))
    (row,) = table_rows(markdown(found), "Resources")
    assert row["Label"] == LONG_LABEL
    assert decoded(found)["resources"][0]["label"] == LONG_LABEL


def test_active_work_is_listed_when_nothing_is_live_and_is_no_issue() -> None:
    found = report(Parts(operations=(WORK,)))
    text = markdown(found)
    (work,) = table_rows(text, "Active work")
    assert (work["Operation"], work["Stage"], work["Targets"]) == (
        "op-7",
        "instance_create",
        "instance vast:9",
    )
    assert "No tool-labelled or recorded resources were listed." in text
    assert "## Attention" not in text
    assert (found.status_exit, found.reconcile_exit) == (0, 0)
