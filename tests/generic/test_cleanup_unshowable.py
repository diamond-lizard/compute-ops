#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_cleanup_unshowable.py
"""What cannot be shown is never agreed to, and never loses a report."""

import io
from typing import TYPE_CHECKING, Never

import pytest
from fake_terminal import FakeTerminal, unexpected_prompt
from fake_waiting import instant_waiting
from local_failure_ports import Deletable
from rent_preview_support import preview, survivor
from rental_selection_terms_support import ASK
from vast_rental_adapter_support import Rig

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.rent_preview import Preview
from compute_ops.core.rent_types import Askers, RentRequest, RentResult, Status
from compute_ops.core.rental_charge_choice import acknowledge
from compute_ops.core.rental_selection_types import SelectionError
from compute_ops.core.retry_quit_choice import Terminal
from compute_ops.providers.vast.rental_adapter import rent_vast

pytest_plugins = ("installed_fixtures",)

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site

SHOWN = "could not be shown or answered"


class Killed(BaseException):
    """Stands for the process dying; a rental handles every ordinary error."""


def closed() -> io.StringIO:
    """Return a stream which was already closed."""
    stream = io.StringIO()
    stream.close()
    return stream


def ended(_: str) -> Never:
    """End the input instead of answering."""
    raise EOFError


def unshown(rig: Rig, *, eof: bool = False) -> RentResult:
    """Rent with a consent question which cannot be shown, or whose input ends."""
    output = io.StringIO() if eof else closed()
    ask = ended if eof else unexpected_prompt
    said = Confirmation(ask=ask, output=output, input_stream=FakeTerminal())
    other = Terminal(unexpected_prompt, None, FakeTerminal())
    request = RentRequest(ASK, instant_waiting(rig.clock), 1)
    askers = Askers(said, other, other)
    return rent_vast(rig.wiring(), rig.access, request, askers)


@pytest.mark.parametrize("eof", [False, True], ids=["unshown", "input-ended"])
def test_unanswerable_terms_are_a_clean_refusal(tmp_path: Path, *, eof: bool) -> None:
    rig = Rig(tmp_path)
    with pytest.raises(SelectionError, match=SHOWN):
        unshown(rig, eof=eof)
    assert rig.wire.sent("PUT") == []


@pytest.mark.parametrize("eof", [False, True], ids=["unshown", "input-ended"])
def test_unanswerable_terms_keep_the_report_of_earlier_work(
    tmp_path: Path, *, eof: bool
) -> None:
    rig = Rig(tmp_path, wire=Deletable())

    def die() -> None:
        raise Killed

    rig.ssh.during = die
    with pytest.raises(Killed):
        rig.rent()
    rig.ssh.during = lambda: None
    result = unshown(rig, eof=eof)
    assert result.status is Status.BLOCKED
    assert SHOWN in result.detail
    assert "Earlier rental" in result.detail
    assert len(rig.wire.sent("PUT")) == 1


def test_an_unshown_charge_question_acknowledges_nothing(
    installed_site: Site,
) -> None:
    found = preview(survivor(installed_site))
    assert isinstance(found, Preview)
    assert found.assessment.items
    terminal = Terminal(unexpected_prompt, closed(), FakeTerminal())
    assert acknowledge(terminal, found.assessment, "compute-ops") is None
