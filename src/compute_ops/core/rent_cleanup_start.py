#!/usr/bin/env python3
# Imported by a failed delivery: say that cleanup starts and hold the first Ctrl-C.
"""One line, before the first cleanup request; losing it never stops the cleanup."""

from contextlib import contextmanager, nullcontext, suppress
from functools import partial
from typing import TYPE_CHECKING

from compute_ops.core.interrupt_hold import first_held, replaceable
from compute_ops.core.rent_cleanup_line import held_line, start_line
from compute_ops.core.rent_delivery_proven import proven_facts
from compute_ops.core.rent_delivery_types import Status

if TYPE_CHECKING:
    from collections.abc import Iterator

    from compute_ops.core.rent_flow import Flow


def _say(flow: Flow, line: str) -> None:
    """Say the line; a line that cannot be written never stops the cleanup."""
    with suppress(Exception):
        flow.ports.notice(line)


def _noted(flow: Flow) -> None:
    """Say that a held press was noted."""
    flow.ports.notice(held_line(flow))


@contextmanager
def announced_cleanup(flow: Flow, status: Status, why: str) -> Iterator[None]:
    """Mark the flow as cleaning, say so once and hold the first Ctrl-C back.

    A cleanup the operator's Ctrl-C started is not held: the next press stops it.
    ``flow.facts`` is read here. Nothing is said when no create can have left.
    """
    default = replaceable()
    held = default and status is not Status.INTERRUPTED
    flow.ctrl_c.say = partial(_noted, flow)
    with first_held(flow.ctrl_c) if held else nullcontext():
        flow.cleaning = True  # only now: an earlier Ctrl-C still starts cleanup
        flow.sent.noted(flow.run.unsaved)
        flow.facts = proven_facts(flow)
        if flow.sent.creates:
            _say(flow, start_line(flow, why, held=held, default=default))
        yield
