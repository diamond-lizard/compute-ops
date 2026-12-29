#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_startup_narration.py
"""A rental names its billing instance, then tells what its startup is doing."""

from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

from fake_openssh import FakeOpenSsh, keys_in, option
from fake_terminal import FakeTerminal
from vast_rental_adapter_support import Rig
from vast_rental_wire_support import NEW, Wire, answer

from compute_ops.core.command_runner import CommandResult
from compute_ops.core.progress_preference import ProgressPreference
from compute_ops.core.rent_delivery_types import Status
from compute_ops.providers.vast.readiness import RETRYING

if TYPE_CHECKING:
    from collections.abc import Sequence

    import pytest

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse
    from compute_ops.providers.vast.rental_adapter import VastRentalWiring

NOTICE = (
    "Offer vast:77 accepted.\n"
    "Instance vast:4242 created. It now bills. Startup may take up to 600 seconds."
)


class Pulling(Wire):
    """Vast which reports a loading instance, without endpoint, for seven reads."""

    reads = 0

    def send(self, request: HttpRequest) -> HttpResponse:
        """Answer the first reads of the instance as still pulling its image."""
        route = (request.method, urlsplit(request.url).path)
        if route == ("GET", f"/api/v0/instances/{NEW}/") and self.reads < 7:
            self.reads += 1
            self.requests.append(request)
            loading = {"id": NEW, "actual_status": "loading"}
            assert self.record is not None
            loading |= {"status_msg": "pulling\x1b[2J", "label": self.record["label"]}
            return answer({"instances": loading})
        return super().send(request)


class Unready(FakeOpenSsh):
    """An instance which refuses the key once, as one may just after running."""

    refused = False

    def ssh(self, command: Sequence[str]) -> CommandResult:
        """Refuse the first login, having recorded the host key as ssh does."""
        if self.refused:
            return super().ssh(command)
        self.refused = True
        known = Path(option(command, "UserKnownHostsFile"))
        if not keys_in(known):
            self.remember(known)
        return CommandResult(255, "", "Permission denied (publickey).")


class Watched(Rig):
    """A rig whose rental narrates onto a terminal."""

    terminal: FakeTerminal

    def wiring(self) -> VastRentalWiring:
        """Give the rental's waits a watched progress stream."""
        base = super().wiring()
        shown = ProgressPreference(stream=self.terminal)
        return replace(base, waiting=replace(base.waiting, progress=shown))


def test_the_whole_startup_is_told_on_one_clock(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rig = Watched(tmp_path, wire=Pulling(), ssh=Unready())
    rig.terminal = FakeTerminal()
    done = rig.rent().delivery
    assert done is not None
    assert done.status is Status.READY
    told = rig.terminal.getvalue().splitlines()
    assert told == [
        "[00:00 / 10:00] loading > pulling\\x1b[2J",
        "[01:00 / 10:00] no change",
        "[01:10 / 10:00] running",
        f"[01:10 / 10:00] {RETRYING}",
    ]
    shown = capsys.readouterr()
    assert f"\n{NOTICE}\n" in f"\n{shown.err}"
    for line in NOTICE.splitlines():
        assert line not in shown.out
