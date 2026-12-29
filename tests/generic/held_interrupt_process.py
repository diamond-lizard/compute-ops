#!/usr/bin/env python3
# Run in a spawned child: a program with its own SIGINT handler rents through us.
"""The handler is installed in the child alone; the runner's own is never touched."""

import signal
from typing import TYPE_CHECKING

from held_interrupt_rig import mismatch, rigged
from rent_delivery_support import plan_of
from test_rent_delivery import go

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path
    from types import FrameType


def own_handler(parent: Path, conn: Connection) -> None:
    """Fail a rental, press twice during its delete and report what happened."""
    noted: list[int] = []

    def own(signum: int, _frame: FrameType | None) -> None:
        noted.append(signum)

    signal.signal(signal.SIGINT, own)
    site, ports, steps, port = rigged(parent, {"delete instance": 2}, world=mismatch())
    done = go(site, plan_of(site), ports)
    kept = signal.getsignal(signal.SIGINT) is own
    said = [line for line in steps.seen if "Ctrl-C" in line]
    conn.send((len(noted), kept, done.held_back, port.sends, said))
    conn.close()
