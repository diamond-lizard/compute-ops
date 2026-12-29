#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt_blacklist.py
"""A held press changes neither the delete nor the blacklist entry after it."""

from typing import TYPE_CHECKING
from urllib.parse import urlsplit

import pytest
from auto_blacklist_support import ONE, Reporting, entries
from auto_blacklist_text import LIMIT_REASON, added_line
from held_interrupt_support import NOTED, press
from vast_rental_adapter_support import Rig

from compute_ops.api_outcomes import Blacklisting

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.vast.http_types import HttpRequest, HttpResponse

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


class Pressed(Reporting):
    """Press Ctrl-C as the delete arrives."""

    def send(self, request: HttpRequest) -> HttpResponse:
        """Press, then answer as scripted."""
        if (request.method, urlsplit(request.url).path) == ("DELETE", ONE):
            press()
        return super().send(request)


def test_the_machine_is_still_listed_after_a_held_press(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    wire = Pressed({})
    rig = Rig(tmp_path, wire=wire)
    rig.ssh.up = False
    result = rig.rent()
    assert result.delivery is not None
    assert result.delivery.held_back
    assert result.delivery.blacklisting is Blacklisting.ADDED
    assert added_line(LIMIT_REASON) in result.detail
    assert len(entries(rig.access.root)) == 1
    assert len(wire.sent("DELETE")) == 1
    assert capsys.readouterr().err.count(NOTED) == 1
