#!/usr/bin/env python3
# Check the separate acknowledgement outside the writer and its locked recheck.
"""Only a terminal yes covers the scope shown; any change forces a fresh preview."""

import io
from dataclasses import replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any

import pytest
import rental_charge_support as rc
from destroy_resume_support import KindPort
from fake_terminal import FakeTerminal, unexpected_prompt

from compute_ops.core.rental_charge_choice import acknowledge, revalidate
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.exposure import Rate
from compute_ops.core.state.locks import WriterBusyError, writer
from compute_ops.core.state.schema import StateError

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from destroy_support import Site

    from compute_ops.core.rental_charge_observe import Reader
    from compute_ops.core.state.exposure import ExposureReview, ExposureScope


def priced(amount: str) -> Reader:
    return lambda _: Rate(Decimal(amount), "USD", "hour")


def recheck(place: Site, ack: ExposureScope | None, amount: str) -> ExposureReview:
    port = KindPort([Presence.LIVE, Presence.UNKNOWN])
    with writer(place.access.root) as owner:
        req = rc.request(place, rc.resolving(place, port), priced(amount))
        review = revalidate(owner, req, ack)
    assert review is not None
    return review


CHANGES: dict[str, tuple[Any, str]] = {
    "rate": (lambda s: s, "0.6"),
    "missing": (lambda _: None, "0.5"),
    "revision": (lambda s: replace(s, observed=replace(s.observed, revision=0)), "0.5"),
}


def test_both_groups_are_shown_apart_and_yes_acknowledges_exactly_them(
    installed_site: Site,
) -> None:
    place = installed_site
    found = rc.scene(place, priced("0.5"))
    out = io.StringIO()

    def answer(_: str) -> str:
        with writer(place.access.root):
            return "yes"

    terminal = Terminal(answer, out, FakeTerminal())
    assert acknowledge(terminal, found, "compute-ops") == found.scope
    text = out.getvalue()
    assert text.index("Still on the account:") < text.index("Could not be read")
    assert "current rate 0.5 USD/hour, accepted rate unknown" in text
    assert recheck(place, found.scope, "0.5").acknowledged == found.scope


@pytest.mark.parametrize("reply", ["no", "", "yes please", None, "yes"])
def test_no_yes_from_a_terminal_acknowledges_nothing(
    installed_site: Site, reply: str | None
) -> None:
    found = rc.scene(installed_site)

    def answer(_: str) -> str:
        if reply is None:
            raise EOFError
        return reply

    stream = io.StringIO() if reply == "yes" else FakeTerminal()
    terminal = Terminal(answer, io.StringIO(), stream)
    assert acknowledge(terminal, found, "compute-ops") is None


def test_a_held_writer_refuses_before_any_prompt(installed_site: Site) -> None:
    found = rc.scene(installed_site)
    with writer(installed_site.access.root), pytest.raises(WriterBusyError):
        acknowledge(Terminal(unexpected_prompt, None, FakeTerminal()), found, "x")


@pytest.mark.parametrize("change", sorted(CHANGES))
def test_a_missing_or_stale_acknowledgement_forces_a_fresh_preview(
    installed_site: Site, change: str
) -> None:
    tweak, amount = CHANGES[change]
    ack = tweak(rc.scene(installed_site, priced("0.5")).scope)
    with pytest.raises(StateError, match=r"(?i)acknowledge"):
        recheck(installed_site, ack, amount)
