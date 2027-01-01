#!/usr/bin/env python3
# Check destroy commands on real state: consent and account proof.
"""Only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_answers import DELETED, EMPTY, LIVE
from destroy_ledger import deletions, recorded
from destroy_records import instance
from destroy_recovery_support import restore

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site


def test_advance_consent_destroys_once(installed_site: Site, tmp_path: Path) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path, LIVE, LIVE, DELETED, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 0, done.stderr
    assert "Destroyed instance vast:9." in done.stdout
    billing = "Check charges on the provider's billing page"
    last = f"{billing}; status does not show them for destroyed resources."
    assert done.stdout.splitlines()[-1] == last
    assert sent(at) == ["/api/v0/instances/9/"]
    assert recorded(installed_site) == ()


def test_a_declined_destroy_sends_nothing(installed_site: Site, tmp_path: Path) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path, LIVE)
    at.replies = ["no"]
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 1
    assert "nothing was destroyed" in done.stderr
    assert sent(at) == []
    assert deletions(installed_site) == ()


def test_an_unproven_account_is_refused_without_requests(
    installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path)
    at.proof = None
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    assert "could not be shown to belong" in done.stderr
    assert sent(at) == []


def test_recovery_refuses_advance_consent(installed_site: Site, tmp_path: Path) -> None:
    instance(installed_site)
    restore(installed_site)
    at = desk(installed_site, tmp_path, LIVE)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert done.exit_code == 1
    assert "omit advance consent" in done.stderr
    assert sent(at) == []
    assert deletions(installed_site) == ()
