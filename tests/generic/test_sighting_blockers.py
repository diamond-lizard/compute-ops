#!/usr/bin/env python3
# Check what a refused or acknowledged restore says about unseen instances.
"""Real backups and a damaged disposable row; only the answers are scripted."""

from typing import TYPE_CHECKING

from destroy_records import instance
from destroy_support import site
from older_state_support import mark_older
from restore_install_script import Script
from restore_preflight_support import active_database, damage
from sighting_restore_support import backup, restore_over

from compute_ops.cli.restore_blocker_text import blocker_lines
from compute_ops.cli.restore_preview_text import gap_lines
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.recovery.preflight_gap_types import GapReason

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def _refusal(parent: Path, place: Site, source: Path) -> str:
    result = restore_over(parent, place, source)
    assert isinstance(result, Refused)
    assert result.preview is not None
    return "\n".join(blocker_lines(result.preview))


def test_a_lost_unseen_instance_is_named_with_both_next_steps(tmp_path: Path) -> None:
    place = site(tmp_path)
    older = backup(place)
    instance(place, unseen=True)
    text = _refusal(tmp_path, place, older)
    assert "Instance vast:9 on account" in text
    assert "was never seen since it was created" in text
    assert "If it is listed: compute-ops destroy-instance vast:9" in text
    assert "compute-ops adopt --instance vast:9 keeps it" in text
    assert "If it is not listed: a restore that loses its record stays refused" in text
    assert "forget --instance vast:9, which does not prove" in text


def test_a_damaged_price_of_an_unseen_instance_names_destroy(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    source = backup(place)
    sql = "UPDATE instance_terms SET hourly_rate = 'damaged'"
    damage(active_database(place.bound.root), sql)
    text = _refusal(tmp_path, place, source)
    assert "Unreadable unseen rental attempt" in text
    assert "check instance vast:9 in the Vast console" in text
    assert "Only a saved price of its creation is damaged" in text
    assert "run compute-ops destroy-instance vast:9, and restore again" in text
    assert "forget --" not in text
    assert "preserves this evidence" not in text


def test_an_older_active_schema_cannot_be_compared(tmp_path: Path) -> None:
    place = site(tmp_path)
    source = backup(place)
    mark_older(active_database(place.bound.root))
    script = Script(place.bound.root)
    assert isinstance(restore_over(tmp_path, place, source, script), Installed)
    gaps = script.previews[0].uncertainty
    assert [gap.reason for gap in gaps] == [GapReason.OLDER_SCHEMA]
    text = gap_lines(gaps)[0]
    assert "this release cannot read or upgrade" in text
    assert "Check the provider's console first" in text
    assert "migrate-state" not in text
