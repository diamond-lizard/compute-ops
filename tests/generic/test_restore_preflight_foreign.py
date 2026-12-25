#!/usr/bin/env python3
# Refuse to interpret a damaged catalog or another installation's database.
"""Damage is one logical change to a disposable database, never production code."""

from typing import TYPE_CHECKING

from attempt_support import POLICY
from rental_fixtures import running
from restore_preflight_support import active_database, damage
from state_fixtures import bind

from compute_ops.core.recovery.preflight_gap_types import GapReason, GapSection
from compute_ops.core.recovery.preflight_outgoing import capture_outgoing

if TYPE_CHECKING:
    from pathlib import Path

OTHER = "0123456789ab4def8123456789abcdef"


def test_incompatible_catalog_is_not_interpreted(tmp_path: Path) -> None:
    with running(bind(tmp_path), POLICY) as execution:
        damage(active_database(tmp_path / "state"), "DROP TABLE binding")
        seen = capture_outgoing(execution.owner).exposure
    assert [(g.section, g.reason) for g in seen.gaps] == [
        (GapSection.INSTALLATION, GapReason.INVALID)
    ]
    assert (seen.creates, seen.unreadable_creates, seen.bindings) == ((), (), ())


def test_foreign_installation_identity_is_not_interpreted(tmp_path: Path) -> None:
    with running(bind(tmp_path), POLICY) as execution:
        sql = "UPDATE installation SET installation_id = ?"
        damage(active_database(tmp_path / "state"), sql, OTHER)
        seen = capture_outgoing(execution.owner).exposure
    assert [g.section for g in seen.gaps] == [GapSection.INSTALLATION]
    assert (seen.creates, seen.unreadable_creates) == ((), ())
