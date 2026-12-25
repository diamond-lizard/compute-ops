#!/usr/bin/env python3
# Check that replacing state never loses an instance that has not been seen.
"""Real backups and installation; only the operator's answers are scripted."""

from typing import TYPE_CHECKING

from destroy_records import instance
from destroy_support import site
from sighting_restore_support import backup, restore_over
from sighting_support import seen, seen_ids, unseen

from compute_ops.core.recovery.install_kinds import RefusalKind
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_results import Refused
from compute_ops.core.recovery.preflight_step_types import Step, StepKind

if TYPE_CHECKING:
    from pathlib import Path


def test_a_backup_without_the_unseen_instance_is_refused(tmp_path: Path) -> None:
    place = site(tmp_path)
    older = backup(place)
    found = instance(place, unseen=True)
    result = restore_over(tmp_path, place, older)
    assert isinstance(result, Refused)
    assert result.kind is RefusalKind.BLOCKED
    assert result.preview is not None
    shown = result.preview.base
    (lost,) = shown.comparison.lost_creates
    assert (lost.old.attempt.result_id, lost.found) == ("9", None)
    assert lost.old.attempt.label == found.target.label
    assert Step(kind=StepKind.RESOLVE_INSTANCE, argument="vast:9") in shown.steps
    assert unseen(place.bound.root) == ["9"]


def test_a_backup_preserving_the_unseen_instance_is_installed(tmp_path: Path) -> None:
    place = site(tmp_path)
    instance(place, unseen=True)
    result = restore_over(tmp_path, place, backup(place))
    assert isinstance(result, Installed)
    assert unseen(place.bound.root) == ["9"]


def test_restoring_an_unseen_record_over_a_seen_one_restores_unseen(
    tmp_path: Path,
) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    before = backup(place)
    seen(place, found)
    assert isinstance(restore_over(tmp_path, place, before), Installed)
    assert (seen_ids(place.bound.root), unseen(place.bound.root)) == ([], ["9"])


def test_a_backup_that_saw_the_instance_preserves_it(tmp_path: Path) -> None:
    place = site(tmp_path)
    found = instance(place, unseen=True)
    current = backup(place)
    seen(place, found)
    later = backup(place)
    assert isinstance(restore_over(tmp_path, place, current), Installed)
    assert unseen(place.bound.root) == ["9"]
    assert isinstance(restore_over(tmp_path, place, later), Installed)
    assert seen_ids(place.bound.root) == ["9"]
