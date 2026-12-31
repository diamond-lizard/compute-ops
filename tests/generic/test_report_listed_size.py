#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_report_listed_size.py
"""A recorded volume's listed size is compared with the size bought, in both formats."""

import pytest
from common_cost_support import storage_quote
from common_render_rows import unrecorded, volume_row
from common_render_support import Parts, decoded, render, report
from common_render_text_support import markdown

BOUGHT = 10  # the size every storage quote bought
HEAD = "## Changed sizes"


@pytest.mark.parametrize("listed", [12, 8])
def test_a_different_listed_size_is_warned_about_with_both_sizes(listed: int) -> None:
    row = volume_row("2", quote=storage_quote("0.2"), size=listed)
    found = report(Parts(resources=(row,)))
    block = markdown(found).split(f"{HEAD}\n\n", 1)[1].split("\n\n", 1)[0]
    assert block == (
        f"- vast:2: warning: listed with {listed} GiB now, not the {BOUGHT} GiB bought"
    )
    (shown,) = decoded(found)["resources"]
    assert shown["size_difference"] == {"bought_gb": BOUGHT, "listed_now_gb": listed}
    assert render(found).exit_code == 0


def test_an_equal_unknown_or_unrecorded_size_is_not_warned_about() -> None:
    equal = volume_row("1", quote=storage_quote("0.2"), size=BOUGHT)
    unknown = volume_row("2", quote=storage_quote("0.2"), size=None)
    manual = volume_row("3", quote=None, size=BOUGHT + 5)
    gone = unrecorded(volume_row("4", quote=storage_quote("0.2"), size=BOUGHT + 5))
    found = report(Parts(resources=(equal, unknown, manual, gone)))
    assert HEAD not in markdown(found)
    shown = decoded(found)["resources"]
    assert [row["size_difference"] for row in shown] == [None] * 4
