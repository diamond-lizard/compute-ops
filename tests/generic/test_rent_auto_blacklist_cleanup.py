#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_auto_blacklist_cleanup.py
"""The entry is written whatever cleanup did, and never changes its report."""

import re
from functools import partial
from typing import TYPE_CHECKING

from auto_blacklist_support import entries, once_created, reporting
from auto_blacklist_text import ADD, LIMIT_REASON, added_line
from blacklist_support import UNSTAMPED, by_operator, tampered

from compute_ops.api_outcomes import Blacklisting
from compute_ops.core.rent_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rent_types import RentResult

DAMAGE = "UPDATE blacklist SET added_by = 'someone'"


def test_an_unconfirmed_delete_keeps_its_warning(tmp_path: Path) -> None:
    rig, wire = reporting(tmp_path, kept=True)
    rig.ssh.up, wire.watched = False, rig.access.root
    result = rig.rent()
    delivery = result.delivery
    assert delivery is not None
    assert delivery.cleanup is not None
    assert delivery.cleanup.surviving != ()
    for survivor in delivery.resources:
        assert survivor.detail in result.detail
    assert added_line(LIMIT_REASON) in result.detail
    assert len(entries(rig.access.root)) == 1
    assert wire.listed == [0] * len(wire.requests)


def test_a_cleanup_which_cannot_run_keeps_its_warning(tmp_path: Path) -> None:
    rig, wire = reporting(tmp_path)
    rig.ssh.up = False
    rig.ssh.during = once_created(wire, partial(setattr, rig.owner, "account", None))
    result = rig.rent()
    assert "nothing was deleted" in result.detail
    assert "compute-ops destroy-instance vast:4242" in result.detail
    assert added_line(LIMIT_REASON) in result.detail
    assert wire.sent("DELETE") == []
    assert len(entries(rig.access.root)) == 1


def _lines(result: RentResult) -> list[str]:
    """Return the report without the blacklist's line and the random IDs."""
    assert result.delivery is not None
    note = result.delivery.blacklist_note
    assert note in result.detail.splitlines()
    kept = [line for line in result.detail.splitlines() if line != note]
    random = r"[0-9a-f]{32}|(?<=compute_ops_)[0-9a-f]{8}"
    return [re.sub(random, "ID", line) for line in kept]


def test_a_failed_write_only_adds_its_line(tmp_path: Path) -> None:
    healthy, _ = reporting(tmp_path / "healthy")
    broken, wire = reporting(tmp_path / "broken")
    healthy.ssh.up = broken.ssh.up = False
    root = broken.access.root

    def damage() -> None:
        tampered(root, UNSTAMPED)
        tampered(root, DAMAGE)

    broken.ssh.during = once_created(wire, damage)
    expected, found = healthy.rent(), broken.rent()
    assert (found.status, expected.status) == (Status.FOLLOW_UP, Status.FOLLOW_UP)
    assert _lines(found) == _lines(expected)
    assert found.delivery is not None
    assert found.delivery.blacklisting is Blacklisting.FAILED
    assert found.delivery.blacklist_note == (
        "vast machine 20 could not be confirmed as added to the blacklist: A "
        f"machine blacklist entry cannot be read. To add it, {ADD}"
    )


def test_a_machine_listed_meanwhile_keeps_its_entry(tmp_path: Path) -> None:
    rig, wire = reporting(tmp_path)
    rig.ssh.up = False
    add = partial(tampered, rig.access.root, UNSTAMPED)
    rig.ssh.during = once_created(wire, add)
    result = rig.rent()
    assert result.delivery is not None
    assert result.delivery.blacklisting is Blacklisting.KEPT
    kept = "vast machine 20 was already on the blacklist; its entry was kept."
    assert kept in result.detail
    assert entries(rig.access.root) == (by_operator(20),)
