#!/usr/bin/env python3
# Check destroy-volume asks before it deletes, on real state.
"""Only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY_VOLUME, desk, sent
from destroy_answers import DELETED, LISTED
from destroy_ledger import deletions, recorded
from resource_fixtures import adopted

from compute_ops.providers.base.identity import ResourceKind

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def test_a_volume_is_destroyed_after_an_interactive_yes(
    installed_site: Site, tmp_path: Path
) -> None:
    adopted(installed_site.bound, "11", ResourceKind.VOLUME)
    at = desk(installed_site, tmp_path, LISTED, LISTED, DELETED)
    at.replies = ["yes"]
    done = at.invoke(DESTROY_VOLUME, "vast:11")
    assert done.exit_code == 0, done.stderr
    assert "permanently erases all its data" in done.stderr
    billing = "Check charges on the provider's billing page"
    assert done.stdout.splitlines() == [
        "Destroyed volume vast:11.",
        f"{billing}; status does not show them for destroyed resources.",
    ]
    assert len(at.prompts) == 1
    assert sent(at) == ["/api/v0/volumes/"]
    assert recorded(installed_site) == ()


def test_a_declined_volume_destroy_sends_nothing(
    installed_site: Site, tmp_path: Path
) -> None:
    adopted(installed_site.bound, "11", ResourceKind.VOLUME)
    at = desk(installed_site, tmp_path, LISTED)
    at.replies = ["no"]
    done = at.invoke(DESTROY_VOLUME, "vast:11")
    assert done.exit_code == 1
    assert "nothing was destroyed" in done.stderr
    assert sent(at) == []
    assert deletions(installed_site) == ()
    assert recorded(installed_site) == (("volume", "11"),)
