#!/usr/bin/env python3
# Check a rent whose record is damaged while the retry question is open.
"""Providers and people are scripted; the writer, locks, stamps and state are real."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged, tables
from damaged_rate_support import DISK, HOURLY, unchecked
from rent_lifecycle_support import Voices, rent_at
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.rent_types import Status
from compute_ops.core.retry_quit_choice import Disposition

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.core.rent_types import RentResult


class Damaging(Voices):
    """Damage the accepted terms once the retry question is open."""

    left: dict[str, list[str]]
    spoil: Callable[[Path, str], None]
    sql: str

    def answer(self, who: str, prompt: str) -> str:
        """Damage and note every table, then answer as scripted."""
        if who == "retry":
            self.spoil(self.root, self.sql)
            self.left = tables(self.root)
        return Voices.answer(self, who, prompt)


def asked(folder: Path, spoil: Callable[[Path, str], None], sql: str) -> RentResult:
    """Answer quit to a retry question during which the terms are damaged."""
    site = lost_instance_site(folder)
    voices = Damaging(site.bound.root, {"retry": "quit"})
    voices.spoil, voices.sql = spoil, sql
    result = rent_at(site, voices, sessions=sessions(site))
    assert (result.status, result.earlier) == (Status.FOLLOW_UP, ())
    assert result.outcome is not None
    assert result.outcome.disposition is Disposition.UNRESOLVED
    assert "stays unresolved and may still bill" in result.detail
    assert tables(site.bound.root) == voices.left
    assert len(site.instance_orders) == 1
    return result


def test_a_price_damaged_while_asked_releases_nothing(tmp_path: Path) -> None:
    result = asked(tmp_path, damaged, HOURLY)
    assert "Local state changed while the choice was pending" in result.detail


def test_a_damaged_attempt_is_not_offered_for_release(tmp_path: Path) -> None:
    result = asked(tmp_path, unchecked, DISK)
    assert result.outcome is not None
    assert "compute-ops cannot release it" in result.detail
    assert "Check the Vast console for its label" in result.detail
    attempt = result.outcome.attempt_id
    assert f"creation attempt {attempt} cannot be read" in result.detail
    assert "forget" not in result.detail
