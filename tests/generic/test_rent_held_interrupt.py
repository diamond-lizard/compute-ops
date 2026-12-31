#!/usr/bin/env python3
# Run on the host with: pytest tests/generic/test_rent_held_interrupt.py
"""The first Ctrl-C leaves a cleanup which started by itself running."""

import re
import signal
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from held_interrupt_rig import delivered, mismatch, rigged
from held_interrupt_support import BOTH, CONTINUES, NOTED, STEPS
from rent_delivery_support import plan_of
from test_rent_delivery import go

from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.providers.base.ssh_target import SshTarget

pytest_plugins = ("sigint_fixtures",)
pytestmark = pytest.mark.usefixtures("default_sigint")


def _plain(detail: str) -> str:
    return re.sub(r"[0-9a-f]{32}|(?<=compute_ops_)[0-9a-f]{8}", "ID", detail)


@pytest.mark.parametrize(
    ("step", "note"),
    list(zip(STEPS, [CONTINUES, NOTED, NOTED], strict=True)),
    ids=STEPS,
)
def test_one_press_lets_the_cleanup_finish_unchanged(
    tmp_path: Path, step: str, note: str
) -> None:
    calm, unpressed, _, _ = rigged(tmp_path / "calm", {}, world=mismatch())
    expected = delivered(calm, unpressed)
    folder = tmp_path / "pressed"
    site, ports, steps, port = rigged(folder, {step: 1}, world=mismatch())
    done = delivered(site, ports)
    assert steps.presses == {}
    assert (done.status, done.held_back) == (Status.FAILED, True)
    assert port.sends == BOTH
    assert done.cleanup is not None
    assert done.cleanup.surviving == ()
    assert _plain(done.detail) == _plain(expected.detail)
    assert [x for x in steps.seen if "Ctrl-C noted" in x] == [note]


@pytest.mark.parametrize(
    ("step", "sent"), list(zip(STEPS, [[], [], BOTH[:1]], strict=True)), ids=STEPS
)
def test_a_second_press_stops_the_cleanup(
    tmp_path: Path, step: str, sent: list[tuple[str, str]]
) -> None:
    site, ports, steps, port = rigged(tmp_path, {step: 2}, world=mismatch())
    with pytest.raises(KeyboardInterrupt):
        go(site, plan_of(site), ports)
    assert port.sends == sent
    assert len([x for x in steps.seen if "Ctrl-C noted" in x]) == 1


def _interrupted(*_: object) -> SshTarget:
    signal.raise_signal(signal.SIGINT)
    message = "SIGINT did not raise"
    raise AssertionError(message)


def test_after_the_operators_interrupt_the_next_press_stops(tmp_path: Path) -> None:
    site, ports, steps, port = rigged(tmp_path, {"delete instance": 1})
    steps.send = lambda: signal.raise_signal(signal.SIGINT)
    with pytest.raises(KeyboardInterrupt):
        go(site, plan_of(site), replace(ports, target=_interrupted))
    assert port.sends == []
    assert [x for x in steps.seen if "Ctrl-C noted" in x] == []


def _closed(line: str) -> None:
    if "Ctrl-C" in line:  # the cleanup lines; the earlier notice still passes
        message = "standard error is closed"
        raise OSError(message)


def test_lines_which_cannot_be_written_stop_nothing(tmp_path: Path) -> None:
    presses = {"delete instance": 1}
    site, ports, _, port = rigged(tmp_path, presses, world=mismatch())
    done = delivered(site, replace(ports, notice=_closed))
    assert (done.status, done.held_back) == (Status.FAILED, True)
    assert port.sends == BOTH
