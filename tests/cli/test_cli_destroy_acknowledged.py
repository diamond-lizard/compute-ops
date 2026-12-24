#!/usr/bin/env python3
# Check destroy-instance text, exit status and settings after an acknowledgement.
"""Real commands and state; only the wire and the operator are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_answers import DELETED, EMPTY, GONE, LISTING, LIVE
from destroy_ledger import deletions, recorded
from destroy_records import instance
from fake_transport import ok

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from click.testing import Result
    from destroy_support import Site
    from fake_transport import Answer

BUDGET = ("cleanup_destroy_attempts", "cleanup_destroy_wait_seconds")
BROKEN = ok('{"instances": []}')
SENT = ["/api/v0/instances/9/"]


def acknowledged(place: Site, folder: Path, *listings: Answer) -> Result:
    """Have the delete of instance 9 acknowledged, then answer the listings."""
    at = desk(place, folder, LIVE, LIVE, DELETED, *listings)
    done = at.invoke(DESTROY, "vast:9", "--yes")
    assert sent(at) == SENT
    return done


@pytest.mark.parametrize(
    ("listing", "said"),
    [(LISTING, "is still listed"), (BROKEN, "existence is unknown")],
)
def test_an_unconfirmed_delete_exits_1_and_names_the_command(
    installed_site: Site, tmp_path: Path, listing: Answer, said: str
) -> None:
    instance(installed_site)
    done = acknowledged(installed_site, tmp_path, listing, listing)
    assert done.exit_code == 1
    assert said in done.stderr
    assert "compute-ops destroy-instance vast:9" in done.stderr
    assert "acknowledged and saved" in done.stderr
    assert "at most 2 seconds" in done.stderr
    assert "Destroyed" not in done.stdout


@pytest.mark.parametrize("known", [True, False], ids=["recorded", "unrecorded"])
def test_closing_an_absent_one_needs_no_budget_settings(
    installed_site: Site, tmp_path: Path, *, known: bool
) -> None:
    if known:
        instance(installed_site)
    acknowledged(installed_site, tmp_path, LISTING, LISTING)
    at = desk(installed_site, tmp_path, GONE, EMPTY, EMPTY)
    done = at.invoke(DESTROY, "vast:9", "--yes", without=BUDGET)
    assert done.exit_code == 0, done.stderr
    assert "later rental" not in done.stderr
    assert "was already gone" in done.stdout
    assert "nothing was sent by this run" in done.stdout
    assert sent(at) == []
    assert deletions(installed_site) == (("instance", "9", "deleted"),)
    assert recorded(installed_site) == ()


def test_a_still_listed_one_needs_them_before_anything_is_sent(
    installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    acknowledged(installed_site, tmp_path, LISTING, LISTING)
    at = desk(installed_site, tmp_path, GONE, LISTING)
    done = at.invoke(DESTROY, "vast:9", "--yes", without=BUDGET)
    assert done.exit_code == 1
    assert "cleanup_destroy_attempts" in done.stderr
    assert sent(at) == []
