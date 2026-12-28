#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_blacklist.py
"""Search hides and counts offers on blacklisted machines, or marks them."""

import json
from typing import TYPE_CHECKING

from blacklist_support import added, by_operator
from cli_search_support import GPU, READ, World
from cli_search_wire import OFFER
from state_fixtures import bind
from test_cli_search_verification import column

if TYPE_CHECKING:
    from pathlib import Path

    import pytest

# Offer 77 is on machine 20 and offer 78 on machine 21.
TWO: list[dict[str, object]] = [
    OFFER,
    {**OFFER, "id": 78, "ask_contract_id": 78, "machine_id": 21},
]
ONE_HIDDEN = "1 offer hidden: blacklisted machine. --show-blacklisted lists it.\n"
TWO_HIDDEN = "2 offers hidden: blacklisted machines. --show-blacklisted lists them.\n"


def searched(world: World, *args: str) -> str:
    """Search instances and require success without any warning."""
    code, out, err = world.run({**READ, **GPU}, "--provider", "vast", *args)
    assert (code, err) == (0, "")
    return out


def listed(tmp_path: Path, capsys: pytest.CaptureFixture[str], *ids: int) -> World:
    """Return a world with two offers and these machines on the blacklist."""
    added(bind(tmp_path), *map(by_operator, ids))
    world = World(tmp_path, capsys)
    world.wire.offers = TWO
    return world


def reasons(document: dict[str, list[dict[str, object]]]) -> list[tuple[object, ...]]:
    return [(q["id"], q["blacklist_reason"]) for q in document["quotes"]]


def test_a_listed_offer_is_hidden_and_counted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = listed(tmp_path, capsys, 20)
    text = searched(world)
    assert text.endswith(f"\n{ONE_HIDDEN}")
    assert "vast:78" in text
    assert "vast:77" not in text
    assert "Blacklisted" not in text
    document = json.loads(searched(world, "--json"))
    assert document["blacklist"] == {"applied": True, "problem": None, "hidden": 1}
    assert reasons(document) == [("78", None)]


def test_hiding_every_offer_is_said(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = listed(tmp_path, capsys, 20, 21)
    text = searched(world)
    assert text.endswith(f"\nAll offers were hidden.\n{TWO_HIDDEN}")
    assert "No offers were returned." not in text
    document = json.loads(searched(world, "--json"))
    assert (document["quotes"], document["blacklist"]["hidden"]) == ([], 2)


def test_show_blacklisted_marks_offers_with_the_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = listed(tmp_path, capsys, 20)
    text = searched(world, "--show-blacklisted")
    assert column(text, "Blacklisted") == ["slow disk", "-"]
    assert "hidden:" not in text
    document = json.loads(searched(world, "--show-blacklisted", "--json"))
    assert document["blacklist"] == {"applied": True, "problem": None, "hidden": 0}
    assert reasons(document) == [("77", "slow disk"), ("78", None)]


def test_verification_warnings_describe_the_offers_shown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    world = listed(tmp_path, capsys, 20)
    world.wire.offers = [{**OFFER, "verification": "deverified"}, TWO[1]]
    searched(world, "--filter", "vast.verified=true")
