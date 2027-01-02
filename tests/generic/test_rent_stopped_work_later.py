#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_stopped_work_later.py
"""After preparation, earlier work is noted until the preview has printed it."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from destroy_resume_support import VOLUME, KindPort, strand
from fake_terminal import FakeTerminal
from port_support import at
from rent_preview_support import Scene, survivor
from stopped_work_support import (
    FULL,
    NOBODY,
    FailingMarket,
    OneLive,
    noted,
    rent_stopping,
)

from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.deletion_types import Presence

if TYPE_CHECKING:
    from destroy_support import Site

pytest_plugins = ("installed_fixtures",)


def _settling(place: Site) -> Scene:
    strand(place, at())
    port = KindPort([Presence.ABSENT])
    return Scene(place.access, place.bound.account, port=port)


@pytest.mark.parametrize("kind", [OSError, KeyboardInterrupt])
def test_a_failed_program_check_carries_the_earlier_work(
    installed_site: Site, kind: type[BaseException]
) -> None:
    scene, shown = _settling(installed_site), io.StringIO()

    def broken() -> None:
        raise kind(FULL)

    pre = replace(scene.preflight(), programs=broken)
    with pytest.raises(kind, match=FULL) as caught:
        rent_stopping(scene, pre, NOBODY, shown)
    assert "Earlier deletion: " in noted(caught.value)
    assert shown.getvalue() == ""


@pytest.mark.parametrize("kind", [RuntimeError, KeyboardInterrupt])
def test_a_failed_charge_question_carries_the_earlier_work(
    installed_site: Site, kind: type[BaseException]
) -> None:
    scene, asked = survivor(installed_site), io.StringIO()
    strand(installed_site, at("11", VOLUME))
    scene.port = OneLive([Presence.UNKNOWN])

    def broken(_prompt: str) -> str:
        raise kind(FULL)

    charges = Terminal(broken, asked, FakeTerminal())
    with pytest.raises(kind, match=FULL) as caught:
        rent_stopping(scene, scene.preflight(), charges, io.StringIO())
    assert "Earlier deletion: " in noted(caught.value)
    assert "Outstanding charges" in asked.getvalue()
    assert "Earlier deletion" not in asked.getvalue()


def test_after_consent_the_preview_has_printed_the_earlier_work(
    installed_site: Site,
) -> None:
    scene, shown = _settling(installed_site), io.StringIO()
    market = scene.market = FailingMarket()

    def arm() -> None:
        market.failure = OSError(FULL)  # only the recheck after consent reads it

    pre = replace(scene.preflight(), programs=arm)
    with pytest.raises(OSError, match=FULL) as caught:
        rent_stopping(scene, pre, NOBODY, shown)
    assert "Earlier deletion: " in shown.getvalue()
    assert noted(caught.value) == ""
