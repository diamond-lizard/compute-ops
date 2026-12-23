#!/usr/bin/env python3
# Check an interrupted destroy says what may still exist and how to finish.
"""Real state and the root group; only the wire and the waiting are scripted."""

from typing import TYPE_CHECKING

import pytest
from cli_resource_action_destroy_support import desk, sent
from destroy_answers import LIVE
from destroy_ledger import deletions
from destroy_records import instance
from fake_transport import ScriptedTransport, lost_connection

from compute_ops.cli.resource_action import destroy_command
from compute_ops.main import RootGroup

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site

    from compute_ops.cli.resource_action_host import ResourceHost
    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse


class Interrupted(ScriptedTransport):
    """Ctrl-C arrives just after the DELETE has left."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer reads as scripted; record the DELETE and interrupt."""
        if request.method == "DELETE":
            self.requests.append(request)
            raise KeyboardInterrupt
        return super().send(request)


def interrupt(_: float) -> None:
    raise KeyboardInterrupt


def rooted(host: Callable[[], ResourceHost]) -> RootGroup:
    """Put the command under the root group, which prints interrupt notices."""
    root = RootGroup({})
    root.add_command(destroy_command("instance", host))
    return root


@pytest.mark.parametrize("stage", ["after-delete", "retry-wait"])
def test_an_interrupted_destroy_says_the_target_may_still_bill(
    installed_site: Site, tmp_path: Path, stage: str
) -> None:
    instance(installed_site)
    at = desk(installed_site, tmp_path)
    if stage == "after-delete":
        at.wire = Interrupted([LIVE, LIVE])
    else:
        at.wire = ScriptedTransport([LIVE, LIVE, lost_connection()])
        at.sleep = interrupt
    done = at.invoke(rooted, "destroy-instance", "vast:9", "--yes")
    assert done.exit_code == 1
    assert "destroy-instance was interrupted." in done.stderr
    assert "may still exist and be billing" in done.stderr
    assert "compute-ops destroy-instance vast:9" in done.stderr
    assert "Traceback" not in done.stderr
    assert sent(at) == ["/api/v0/instances/9/"]
    assert deletions(installed_site) == (("instance", "9", "pending"),)
