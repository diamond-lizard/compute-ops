#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_cleanup_line_vast.py
"""Each failed startup is announced once, before its delete, with masked text."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from auto_blacklist_support import ONE, Reporting
from test_rent_auto_blacklist import MASKED, SAID
from vast_rental_adapter_support import Rig

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")

PREFIX = "Rental startup ended: "
TAIL = (
    ". compute-ops now tries to delete what this rental created: instance "
    "vast:4242. Ctrl-C now: one press does not stop this, a second one does, and "
    "what is not yet deleted may then keep billing."
)
UNREADY = "InstanceStartupFailedError: the instance did not become ready; "
ADDRESS = "203.0.113.9"


class Watching(Reporting):
    """Run ``at_delete`` as the delete arrives."""

    at_delete: Callable[[], None]

    def send(self, request: HttpRequest) -> HttpResponse:
        """Note what was said so far, then answer as scripted."""
        if (request.method, urlsplit(request.url).path) == ("DELETE", ONE):
            self.at_delete()
        return super().send(request)


# What each read carries, whether it names an endpoint and whether ssh answers.
EXITED = ({"actual_status": "exited", "status_msg": SAID}, True, True)
ERRORS = ({"actual_status": "loading", "status_msg": f"error: {ADDRESS} port 40"},)
SILENT = ({"status_msg": "pulling"}, True, False)
WHY_EXITED = (
    f"{UNREADY}the provider reports that startup failed ({MASKED}); "
    "try an offer on another machine"
)


@pytest.mark.parametrize(
    ("script", "why"),
    [
        (EXITED, WHY_EXITED),
        (
            (*ERRORS, False, True),
            f"{UNREADY}the provider reports that startup failed (status loading: ",
        ),
        (
            SILENT,
            (
                "InstanceNeverReadyError: the instance did not become ready; "
                "startup stage timed out: no working SSH with a recorded host key "
                "on vast:4242 within 600s; last seen: "
            ),
        ),
    ],
    ids=["failed-status", "lasting-error", "startup-limit"],
)
def test_a_failed_startup_is_announced_before_its_delete(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    script: tuple[dict[str, object], bool, bool],
    why: str,
) -> None:
    changed, named, up = script
    before: list[str] = []
    wire = Watching(changed, named=named)
    wire.at_delete = lambda: before.append(capsys.readouterr().err)
    rig = Rig(tmp_path, wire=wire)
    rig.ssh.up = up
    assert rig.rent().delivery is not None
    (early,) = before
    later = capsys.readouterr().err
    (line,) = [x for x in early.splitlines() if x.startswith(PREFIX)]
    assert line.startswith(PREFIX + why)
    assert line.endswith(TAIL)
    assert ADDRESS not in line
    assert PREFIX not in later
