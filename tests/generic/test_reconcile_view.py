"""Tests for rendering a reconciliation as the operator reads it."""

from vast_engine.reconcile_summary import summary_line
from vast_engine.reconcile_types import ReconciliationPayload
from vast_engine.reconcile_view import reconcile_markdown

VANISHED_LABEL = "speakjump_ops_aa661f3dc8f845d2a410a1eff80f1424"
LIVE_LABEL = "speakjump_ops_a9"
VANISHED = {
    "kind": "volume",
    "label": VANISHED_LABEL,
    "machine_id": 54907,
    "vast_id": 48511849,
}
LIVE = {
    "kind": "instance",
    "label": LIVE_LABEL,
    "machine_id": 6,
    "vast_id": 9,
    "price_per_hour": 0.3,
    "cost_estimate": "2.0h at $0.300/hour, about $0.60 so far",
}


def payload(
    *,
    unattributable: list[dict[str, object]] | None = None,
    vanished: list[dict[str, object]] | None = None,
    unclear_attempts: list[str] | None = None,
    orphaned_host_keys: list[str] | None = None,
    live: list[dict[str, object]] | None = None,
) -> ReconciliationPayload:
    """Return a reconciliation payload with nothing found in it."""
    return {
        "unattributable": unattributable or [],
        "vanished": vanished or [],
        "unclear_attempts": unclear_attempts or [],
        "orphaned_host_keys": orphaned_host_keys or [],
        "live": live or [],
    }


def test_an_all_clear_report_is_one_summary_over_explicit_nones() -> None:
    text = reconcile_markdown(payload())
    assert text == (
        "reconcile — account and records agree; nothing is live\n"
        "vanished: none\n"
        "unattributable: none\n"
        "unclear creation attempts: none\n"
        "orphaned host-key records: none"
    )


def test_vanished_records_become_a_table_carrying_the_whole_label() -> None:
    text = reconcile_markdown(payload(vanished=[VANISHED]))
    assert text.startswith("reconcile — 1 vanished record")
    assert "| kind" in text
    assert "| vast id" in text
    assert "48511849" in text
    assert "54907" in text
    assert VANISHED_LABEL in text


def test_live_resources_show_price_cost_and_a_count_in_the_summary() -> None:
    text = reconcile_markdown(payload(live=[LIVE]))
    assert text.startswith(
        "reconcile — account and records agree; 1 live resource"
    )
    assert "\nlive\n" in text
    assert "$0.300/h" in text
    assert "$0.60 so far" in text
    assert LIVE_LABEL in text


def test_two_kinds_of_disagreement_are_counted_together() -> None:
    line = summary_line(
        payload(unattributable=[VANISHED], vanished=[VANISHED, VANISHED])
    )
    assert line == "reconcile — 2 vanished records, 1 unattributable resource"


def test_a_lone_live_resource_is_named_in_the_agreeing_summary() -> None:
    line = summary_line(payload(live=[LIVE, LIVE]))
    assert line == "reconcile — account and records agree; 2 live resources"
