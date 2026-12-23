#!/usr/bin/env python3
# Check how reports show instance states, with make pytest.
"""JSON keeps both words; Markdown adds the provider's only beside unknown."""

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from common_render_rows import instance_row, volume_row
from common_render_support import Parts, decoded, report
from common_render_text_support import markdown, pipe_counts, table_rows

from compute_ops.providers.base.provider_inventory import InstanceInfo, InstanceState

if TYPE_CHECKING:
    from compute_ops.core.reports.report_types import ReportRow


def _row(state: InstanceState, word: str | None) -> ReportRow:
    found = instance_row()
    info = found.observation
    assert isinstance(info, InstanceInfo)
    return replace(found, observation=replace(info, state=state, raw_state=word))


def test_json_gives_the_portable_state_then_the_providers_word() -> None:
    rows = (
        _row(InstanceState.STARTING, "loading"),
        _row(InstanceState.UNKNOWN, "hibernating"),
        _row(InstanceState.PROVISIONING, None),
        volume_row("4"),
    )
    found = decoded(report(Parts(resources=rows)))["resources"]
    assert [(row["state"], row["raw_state"]) for row in found] == [
        ("starting", "loading"),
        ("unknown", "hibernating"),
        ("provisioning", None),
        (None, None),
    ]


@pytest.mark.parametrize(
    ("state", "word", "cell"),
    [
        (InstanceState.UNKNOWN, "hibernating", "unknown (hibernating)"),
        (InstanceState.UNKNOWN, "RUNNING", "unknown (RUNNING)"),
        (InstanceState.UNKNOWN, "unknown", "unknown"),
        (InstanceState.UNKNOWN, None, "unknown"),
        (InstanceState.UNKNOWN, "", "unknown"),
        (InstanceState.UNKNOWN, " \n", "unknown"),
        (InstanceState.STARTING, "loading", "starting"),
    ],
)
def test_markdown_names_the_providers_word_only_beside_unknown(
    state: InstanceState, word: str | None, cell: str
) -> None:
    text = markdown(report(Parts(resources=(_row(state, word),))))
    (shown,) = table_rows(text, "Resources")
    assert shown["State"] == cell


def test_a_hostile_state_word_cannot_break_the_table() -> None:
    row = _row(InstanceState.UNKNOWN, "a|b\nINJECT\x1b")
    text = markdown(report(Parts(resources=(row, instance_row("2")))))
    assert len(pipe_counts(text)) == 1
    assert "INJECT" not in text.splitlines()
    first, _ = table_rows(text, "Resources")
    assert first["State"] == "unknown (a\\|b\\nINJECT\\x1b)"
