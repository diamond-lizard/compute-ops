"""Tests for rendering a reconciliation as the operator reads it."""

from payload_support import LIVE, LIVE_LABEL, VANISHED, VANISHED_LABEL, Found, payload

from compute_ops.core.reconcile_summary import summary_line
from compute_ops.providers.vast.reconcile_view import reconcile_markdown


def test_an_all_clear_report_is_one_summary_over_explicit_nones() -> None:
    text = reconcile_markdown(payload())
    assert text == (
        "reconcile — account and records agree; nothing is live\n"
        "vanished: none\n"
        "unattributable: none\n"
        "unclear creation attempts: none\n"
        "orphaned host-key records: none\n"
        "interrupted operations: none"
    )


def test_vanished_records_become_a_table_carrying_the_whole_label() -> None:
    text = reconcile_markdown(payload(Found(vanished=[VANISHED])))
    assert text.startswith("reconcile — 1 vanished record")
    assert "| kind" in text
    assert "| vast id" in text
    assert "48511849" in text
    assert "54907" in text
    assert VANISHED_LABEL in text


def test_live_resources_show_price_cost_and_a_count_in_the_summary() -> None:
    text = reconcile_markdown(payload(Found(live=[LIVE])))
    assert text.startswith("reconcile — account and records agree; 1 live resource")
    assert "\nlive\n" in text
    assert "$0.300/h" in text
    assert "$0.60 so far" in text
    assert LIVE_LABEL in text


def test_two_kinds_of_disagreement_are_counted_together() -> None:
    found = Found(unattributable=[VANISHED], vanished=[VANISHED, VANISHED])
    line = summary_line(payload(found))
    assert line == "reconcile — 2 vanished records, 1 unattributable resource"


def test_a_lone_live_resource_is_named_in_the_agreeing_summary() -> None:
    line = summary_line(payload(Found(live=[LIVE, LIVE])))
    assert line == "reconcile — account and records agree; 2 live resources"
