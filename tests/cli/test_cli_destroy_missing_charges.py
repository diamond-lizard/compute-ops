#!/usr/bin/env python3
# Run on the host with: pytest tests/cli/test_cli_destroy_missing_charges.py
"""An empty bandwidth ledger is said before the question, not shown as zero."""

import sys
from typing import TYPE_CHECKING

from cli_resource_action_destroy_support import DESTROY, desk, sent
from destroy_ledger import recorded
from destroy_records import instance
from fake_transport import ok

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

STARTED = ok(
    '{"instances": {"id": 9, "ssh_host": "proxy", "ssh_port": 100, '
    '"start_date": 1787000000.0}}'
)
UNBILLED = ok('{"results": [], "total": 0, "next_token": null}')
NONE_SHOWN = "billed bandwidth: none shown yet by vast.ai; this does not mean zero"


def test_an_empty_ledger_is_said_before_a_declined_question(
    installed_site: Site, tmp_path: Path
) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path, STARTED, UNBILLED)
    at.replies = ["no"]
    at.during = lambda: sys.stderr.write("ASKED NOW\n")
    done = at.invoke(DESTROY, "vast:9")
    assert done.exit_code == 1
    assert done.stderr.index(NONE_SHOWN) < done.stderr.index("ASKED NOW")
    assert "has billed" not in done.stderr
    assert len(at.prompts) == 1
    assert sent(at) == []
    assert recorded(installed_site) == (("instance", "9"),)
