#!/usr/bin/env python3
# Check the markdown report: tables, extras, escaping and cost columns.
"""Dynamic text may be hostile but must never change the document's structure."""

from common_render_facts import instance_quote, volume_quote
from common_render_rows import instance_row, unrecorded, volume_row
from common_render_support import Parts, report
from common_render_text_support import markdown, pipe_counts, table_rows

from compute_ops.core.reports.report_output import ReportMode


def test_status_and_reconcile_share_structure() -> None:
    found = report(Parts(resources=(instance_row(),)))
    status = markdown(found)
    assert status.startswith("# Status report")
    assert markdown(found, ReportMode.RECONCILE) == status.replace(
        "Status", "Reconcile"
    )


def test_hostile_labels_ids_and_extras_cannot_break_a_table() -> None:
    extras: dict[str, dict[str, object]] = {
        "v|x": {"k|\nz": "v\n| INJECT", "ok": {"b": 1, "a": [2]}}
    }
    row = instance_row("x|y\nz", label="a|b\nINJECT", extras=extras)
    text = markdown(report(Parts(resources=(row, instance_row("2")))))
    assert len(pipe_counts(text)) == 1
    assert "a\\|b\\nINJECT" in text
    assert "INJECT" not in text.splitlines()
    assert "v|x.ok" not in text
    assert '{"a": [2], "b": 1}' in text


def test_provider_extras_become_generic_dotted_columns() -> None:
    rows = (
        instance_row("1", extras={"vast": {"machine_id": 7}}),
        instance_row("2", "other", extras={"other": {"zone": "z"}}),
        instance_row("3"),
    )
    first, second, third = table_rows(
        markdown(report(Parts(resources=rows))), "Resources"
    )
    assert (first["vast.machine_id"], first["other.zone"]) == ("7", "-")
    assert (second["vast.machine_id"], second["other.zone"]) == ("-", "z")
    assert third["vast.machine_id"] == "-"


def test_cost_columns_keep_zero_unknown_and_unrecorded_apart() -> None:
    rows = (
        instance_row("1", quote=instance_quote("0")),
        unrecorded(instance_row("2")),
        volume_row("3", quote=volume_quote(), size=10),
        volume_row("4", quote=volume_quote()),
    )
    zero, bare, sized, unsized = table_rows(
        markdown(report(Parts(resources=rows))), "Resources"
    )
    assert (zero["Accepted"], zero["Est. so far"]) == ("0/hour USD", "0 USD")
    assert (bare["Recorded"], bare["Accepted"], bare["Est. so far"]) == ("no", "-", "-")
    assert (sized["Size GiB"], sized["Monthly (accepted)"]) == ("10", "2.0 USD")
    assert (unsized["Size GiB"], unsized["Monthly (accepted)"]) == ("-", "-")
