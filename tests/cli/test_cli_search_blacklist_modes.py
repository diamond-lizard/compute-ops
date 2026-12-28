#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_blacklist_modes.py
"""Volume offers are screened like quotes, and without state nothing changes."""

import json
from typing import TYPE_CHECKING

from cli_search_support import READ, World
from test_cli_search_blacklist import ONE_HIDDEN, TWO, listed, reasons, searched
from test_cli_search_verification import column

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_volume_offers_are_hidden_or_marked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = listed(tmp_path, capsys, 20)
    args = ("--provider", "vast", "--volume-offers", "--new-volume-gb", "8")
    code, text, err = world.run(READ, *args)
    assert (code, err) == (0, "")
    assert text.endswith(f"\nAll offers were hidden.\n{ONE_HIDDEN}")
    code, out, _ = world.run(READ, *args, "--json")
    document = json.loads(out)
    assert (code, document["volume_offers"]) == (0, [])
    assert document["blacklist"]["hidden"] == 1
    code, text, _ = world.run(READ, *args, "--show-blacklisted")
    assert (code, column(text, "Blacklisted")) == (0, ["slow disk"])
    code, out, _ = world.run(READ, *args, "--show-blacklisted", "--json")
    (offer,) = json.loads(out)["volume_offers"]
    assert (code, offer["blacklist_reason"]) == (0, "slow disk")


def test_no_state_yet_hides_nothing_and_creates_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = World(tmp_path, capsys)
    world.wire.offers = TWO
    text = searched(world)
    assert "vast:77" in text
    assert "vast:78" in text
    assert "hidden" not in text
    document = json.loads(searched(world, "--json"))
    assert document["blacklist"] == {"applied": True, "problem": None, "hidden": 0}
    assert reasons(document) == [("77", None), ("78", None)]
    assert not (tmp_path / "state").exists()
