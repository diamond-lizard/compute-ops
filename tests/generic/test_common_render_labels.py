#!/usr/bin/env python3
# Check how both formats say that a recorded resource's listed label differs.
"""A record keeps its costs under any label; only the notes and owned change."""

import pytest
from common_cost_support import storage_quote, transfer_quote
from common_render_facts import LABEL, NOW
from common_render_rows import instance_row, relabelled, unrecorded, volume_row
from common_render_support import Parts, decoded, report
from common_render_text_support import markdown, pipe_counts

from compute_ops.core.reports.report_costs import row_costs, storage_totals

VALID = "compute_ops_" + "cd" * 16
SAID = f"- vast:1: recorded with label {LABEL}, but now listed"
WITHHELD = "; connection details are therefore withheld"


@pytest.mark.parametrize(
    ("label", "owned", "line"),
    [
        ("not-ours", False, f"{SAID} with label not-ours{WITHHELD}"),
        (None, False, f"{SAID} without a label{WITHHELD}"),
        (VALID, True, f"{SAID} with label {VALID}"),
    ],
    ids=["altered", "missing", "another-valid"],
)
def test_a_changed_label_is_named_beside_the_table(
    label: str | None, line: str, *, owned: bool
) -> None:
    row = relabelled(instance_row(), label, owned=owned)
    found = report(Parts(resources=(row,)))
    block = markdown(found).split("## Changed labels\n\n", 1)[1]
    assert block.split("\n\n", 1)[0].strip() == line
    (shown,) = decoded(found)["resources"]
    assert (shown["label"], shown["recorded_label"]) == (label, LABEL)


def test_a_matching_label_adds_no_line_and_no_record_has_no_label() -> None:
    rows = (instance_row("1"), unrecorded(instance_row("2")))
    found = report(Parts(resources=rows))
    assert "## Changed labels" not in markdown(found)
    held = [row["recorded_label"] for row in decoded(found)["resources"]]
    assert held == [LABEL, None]


def test_a_newline_or_pipe_in_a_label_breaks_no_line_or_cell() -> None:
    label = "a\n## Reach|b"
    found = report(Parts(resources=(relabelled(instance_row(), label),)))
    text = markdown(found)
    assert f"{SAID} with label a\\n## Reach|b{WITHHELD}\n" in text
    assert "\n## Reach" not in text
    assert len(pipe_counts(text)) == 1
    assert decoded(found)["resources"][0]["label"] == label


def test_a_volume_note_says_nothing_about_connections() -> None:
    found = report(Parts(resources=(relabelled(volume_row(), None),)))
    text = markdown(found)
    assert f"{SAID} without a label\n" in text
    assert "withheld" not in text


def test_a_relabelled_record_keeps_its_estimate_and_storage_total() -> None:
    machine = instance_row(quote=transfer_quote("0.1", "0.5"))
    costs = row_costs(relabelled(machine, "not-ours"), NOW)
    assert costs is not None
    assert costs.compute is not None
    assert costs.compute.amount == 1
    disk = volume_row("2", quote=storage_quote("0.2"), size=10)
    (total,) = storage_totals([row_costs(relabelled(disk, None), NOW)])
    assert (total.included, total.missing) == (1, 0)
