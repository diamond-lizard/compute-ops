#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_destroy_unreadable_charges.py
"""Refused bandwidth charges are shown as unavailable and do not stop a destroy."""

import sys
from typing import TYPE_CHECKING

import pytest
from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_answers import DELETED, EMPTY
from destroy_ledger import recorded
from destroy_records import instance
from fake_transport import ok, refused

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

STARTED = ok(
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
MARKER = "provider-text-marker"
DENIED = refused(403, "no_permission", MARKER)
UNAVAILABLE = "bandwidth charges so far are unavailable (access denied)"


@pytest.mark.parametrize("args", [(), ("--yes",)], ids=["asked", "in-advance"])
def test_refused_charges_are_shown_and_the_instance_is_destroyed(
    args: tuple[str, ...], installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path, STARTED, DENIED, STARTED, DELETED, EMPTY)
    at.replies = ["yes"]
    at.during = lambda: sys.stderr.write("ASKED NOW\n")
    done = at.invoke(DESTROY, "vast:9", *args)
    assert done.exit_code == 0, done.stderr
    assert UNAVAILABLE in done.stderr
    assert MARKER not in done.stderr + done.stdout
    if args:
        assert at.prompts == []
    else:
        assert len(at.prompts) == 1
        assert done.stderr.index(UNAVAILABLE) < done.stderr.index("ASKED NOW")
    assert sent(at) == ["/api/v0/instances/9/"]
    assert recorded(installed_site) == ()


def test_declining_after_refused_charges_keeps_the_instance(
    installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path, STARTED, DENIED)
    at.replies = ["no"]
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 1
    assert UNAVAILABLE in done.stderr
    assert len(at.prompts) == 1
    assert sent(at) == []
    assert recorded(installed_site) == (("instance", "9"),)
