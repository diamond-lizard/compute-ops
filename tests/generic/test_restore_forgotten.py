#!/usr/bin/env python3
# Check that replacing state never loses a forgotten instance that was never seen.
"""Real backups and installation; only the operator's answers are scripted."""

from typing import TYPE_CHECKING

from destroy_records import instance
from destroy_support import site
from resource_fixtures import absent, live
from returned_adoption_checks import keep
from returned_adoption_support import forgotten_unseen
from sighting_restore_support import backup, restore_over
from sighting_support import unseen

from compute_ops.cli.restore_blocker_text import blocker_lines
from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.recovery.preflight_compare_types import Field
from compute_ops.core.recovery.preflight_step_types import Step, StepKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_backup_without_a_forgotten_instance_is_refused(tmp_path: Path) -> None:
    place = site(tmp_path)
    older = backup(place)
    label = forgotten_unseen(place)
    result = restore_over(tmp_path, place, older)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.BLOCKED
    assert result.preview is not None
    (lost,) = result.preview.base.comparison.lost_creates
    assert (lost.old.attempt.label, lost.found, lost.forgotten) == (label, None, True)
    step = Step(kind=StepKind.RESOLVE_FORGOTTEN, argument="vast:9")
    assert step in result.preview.base.steps
    text = "\n".join(blocker_lines(result.preview))
    assert f"Instance vast:9 on account {lost.old.account}, label {label}" in text
    assert "was forgotten and was never seen" in text
    assert "it is missing from the backup" in text
    assert "adopt --instance vast:9 keeps it" in text


def test_a_backup_holding_it_recorded_or_forgotten_is_installed(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    recorded = backup(place)
    absent(place.bound, live(found), 20, forget=True)
    later = backup(place)
    assert isinstance(restore_over(tmp_path, place, later), Installed)
    assert isinstance(restore_over(tmp_path, place, recorded), Installed)
    assert unseen(place.bound.root) == ["9"]


def test_a_forgotten_copy_does_not_preserve_a_still_recorded_unseen_one(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    recorded = backup(place)
    absent(place.bound, live(found), 20, forget=True)
    later = backup(place)
    assert isinstance(restore_over(tmp_path, place, recorded), Installed)
    result = restore_over(tmp_path, place, later)
    assert isinstance(result, Refused)
    assert result.preview is not None
    (lost,) = result.preview.base.comparison.lost_creates
    assert (lost.differs, lost.forgotten) == ((Field.RECORD,), False)


def test_keeping_a_listed_forgotten_instance_lifts_the_restriction(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    older = backup(place)
    keep(place, forgotten_unseen(place))
    assert isinstance(restore_over(tmp_path, place, older), Installed)
