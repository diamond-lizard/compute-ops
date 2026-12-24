#!/usr/bin/env python3
# Check a saved deletion budget governs, and is never turned into a new one.
"""A refused send leaves a real pending deletion for the next invocation."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_answers import BUSY, DELETED, EMPTY, LIVE
from destroy_ledger import deletions
from destroy_records import instance

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

BUDGET = ("cleanup_destroy_attempts", "cleanup_destroy_wait_seconds")


def left_pending(place: Site, folder: Path) -> None:
    """Record instance 9 and have the provider refuse the first delete."""
    instance(place)
    done = desk(place, folder, LIVE, LIVE, BUSY).invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    assert "may still exist and be billing" in done.stderr


def test_a_new_deletion_needs_its_budget_before_any_access(
    installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path)
    done = at.invoke(DESTROY, "vast:9", "--yes", without=BUDGET)
    assert done.exit_code == 1
    assert "cleanup_destroy_attempts" in done.stderr
    assert at.entries == []


def test_a_pending_deletion_resumes_without_budget_settings(
    installed_site: Site, tmp_path: Path
) -> None:
    left_pending(installed_site, tmp_path)
    at = desk(installed_site, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes", without=BUDGET)
    assert done.exit_code == 0, done.stderr
    assert deletions(installed_site) == (("instance", "9", "deleted"),)


def test_a_deletion_that_ends_during_the_question_is_not_replaced(
    installed_site: Site, tmp_path: Path
) -> None:
    left_pending(installed_site, tmp_path)
    rival = desk(installed_site, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    at = desk(installed_site, tmp_path, LIVE)
    at.replies = ["yes"]
    at.during = lambda: rival.invoke(DESTROY, "vast:9", "--yes")
    done = at.invoke(DESTROY, "vast:9", without=BUDGET)
    assert done.exit_code == 1
    assert "changed since you answered" in done.stderr
    assert sent(at) == []
    assert deletions(installed_site) == (("instance", "9", "deleted"),)
