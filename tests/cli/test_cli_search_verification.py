#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_search_verification.py
"""Search shows each offer's status and warns when the filter is not met."""

import json
from typing import TYPE_CHECKING

import pytest
from cli_search_support import GPU, READ, World
from cli_search_wire import OFFER

if TYPE_CHECKING:
    from pathlib import Path

CHECK = "Check vast.verification for each offer."


def offers(*statuses: str | None) -> list[dict[str, object]]:
    """Return one distinct offer per reported status; None reports nothing."""
    rows: list[dict[str, object]] = []
    for number, status in enumerate(statuses, start=77):
        row = {**OFFER, "id": number, "ask_contract_id": number}
        row["verification"] = status
        rows.append(row)
    return rows


def column(table: str, name: str) -> list[str]:
    """Return the cells under one heading of the listing table."""
    rows = [
        [cell.strip() for cell in line.split("|")]
        for line in table.splitlines()
        if line.startswith("|")
    ]
    index = rows[0].index(name)
    return [row[index] for row in rows[2:]]


def contrary(kind: str, flag: str, count: int) -> str:
    return (
        f"Warning: returned offers that are {kind} despite vast.verified={flag}: "
        f"{count}. {CHECK}\n"
    )


def unconfirmed(flag: str, count: int) -> str:
    return (
        "Warning: returned offers with unknown verification, so "
        f"vast.verified={flag} is unconfirmed: {count}. {CHECK}\n"
    )


@pytest.mark.parametrize(
    ("flag", "statuses", "warned"),
    [
        (None, ("verified", "deverified", "unverified", None), ""),
        ("true", ("verified", "verified"), ""),
        ("false", ("unverified", "deverified"), ""),
        (
            "true",
            ("verified", "deverified", "unverified", None),
            contrary("deverified or unverified", "true", 2) + unconfirmed("true", 1),
        ),
        ("true", (None,), unconfirmed("true", 1)),
        ("true", ("deverified",), contrary("deverified or unverified", "true", 1)),
        (
            "false",
            ("verified", "unverified", "verified", None),
            contrary("verified", "false", 2) + unconfirmed("false", 1),
        ),
        ("false", (None, None), unconfirmed("false", 2)),
    ],
)
def test_every_offer_is_listed_and_a_mismatch_warns_on_stderr(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    flag: str | None,
    statuses: tuple[str | None, ...],
    warned: str,
) -> None:
    world = World(tmp_path, capsys)
    world.wire.offers = offers(*statuses)
    args = ["--provider", "vast"]
    args += [] if flag is None else ["--filter", f"vast.verified={flag}"]
    expected = [status or "unknown" for status in statuses]

    code, table, err = world.run({**READ, **GPU}, *args)
    assert (code, err) == (0, warned)
    assert "Warning" not in table
    assert column(table, "vast.verification") == expected

    code, out, err = world.run({**READ, **GPU}, *args, "--json")
    assert (code, err) == (0, warned)
    quotes = json.loads(out)["quotes"]
    assert [q["extras"]["vast"]["verification"] for q in quotes] == expected
    assert [q["ineligible_reason"] for q in quotes] == [None] * len(expected)
