#!/usr/bin/env python3
# Check a rent whose record is damaged while the retry question is open.
"""Providers and people are scripted; the writer, locks, stamps and state are real."""

from typing import TYPE_CHECKING

from cli_damaged_records_support import damaged, tables
from rent_lifecycle_support import Voices, rent_at
from test_rent_retry_lifecycle import lost_instance_site, sessions

from compute_ops.core.rent_types import Status
from compute_ops.core.retry_quit_choice import Disposition

if TYPE_CHECKING:
    from pathlib import Path


class Damaging(Voices):
    """Damage the accepted terms once the retry question is open."""

    left: dict[str, list[str]]

    def answer(self, who: str, prompt: str) -> str:
        """Damage and note every table, then answer as scripted."""
        if who == "retry":
            damaged(self.root, "UPDATE instance_terms SET hourly_rate = 'x'")
            self.left = tables(self.root)
        return Voices.answer(self, who, prompt)


def test_a_damaged_attempt_is_not_offered_for_release(tmp_path: Path) -> None:
    site = lost_instance_site(tmp_path)
    voices = Damaging(site.bound.root, {"retry": "quit"})
    result = rent_at(site, voices, sessions=sessions(site))
    assert (result.status, result.earlier) == (Status.FOLLOW_UP, ())
    assert result.outcome is not None
    assert result.outcome.disposition is Disposition.UNRESOLVED
    assert "stays unresolved and may still bill" in result.detail
    assert "compute-ops cannot release it" in result.detail
    assert "Check the Vast console for its label" in result.detail
    attempt = result.outcome.attempt_id
    assert f"creation attempt {attempt} cannot be read" in result.detail
    assert "forget" not in result.detail
    assert tables(site.bound.root) == voices.left
    assert len(site.instance_orders) == 1
