#!/usr/bin/env python3
# Imported by the tests of local failures after a create: break one step at a time.
"""Real state and locks; the failing parts are injected ssh, ports and clock."""

import sqlite3
from typing import TYPE_CHECKING

from fake_openssh import FakeOpenSsh
from rent_delivery_support import ports_of
from rental_selection_market_support import selection_ports

from compute_ops.core.rent_delivery import deliver
from compute_ops.core.state.locks import writer
from compute_ops.core.state.schema import StateError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from rent_delivery_support import Site

    from compute_ops.core.command_runner import CommandResult
    from compute_ops.core.rent_delivery_types import Delivery, DeliveryPorts
    from compute_ops.core.rental_selection_ports import SelectionPorts
    from compute_ops.core.rental_selection_types import PreparedRental

FULL = "database or disk is full"
# Each kind of local error, with the only text a report may give for it.
ERRORS = [
    (OSError("disk full"), "disk full"),
    (sqlite3.OperationalError(FULL), f"State database operation failed: {FULL}"),
    (StateError("state is damaged"), "state is damaged"),
    (RuntimeError("SECRET"), "unexpected error in the program (RuntimeError)"),
]


class Raising(FakeOpenSsh):
    """An ssh or ssh-keygen whose launch raises, ``times`` times."""

    def __init__(self, error: Exception, *, at: str, times: int = 99) -> None:
        """Raise ``error`` from the program named ``at``."""
        super().__init__()
        self.error, self.at, self.left = error, at, times

    def ssh(self, command: Sequence[str]) -> CommandResult:
        """Raise for ssh, else connect."""
        self._raise("ssh")
        return super().ssh(command)

    def keygen(self, path: Path) -> CommandResult:
        """Raise for ssh-keygen, else read the file."""
        self._raise("ssh-keygen")
        return super().keygen(path)

    def _raise(self, program: str) -> None:
        if program == self.at and self.left:
            self.left -= 1
            raise self.error


def delivered(
    site: Site,
    plan: PreparedRental,
    ports: DeliveryPorts | None = None,
    selection: SelectionPorts | None = None,
) -> Delivery:
    """Deliver once under a writer, with the site's ports unless replaced."""
    with writer(site.access.root) as owner:
        sel = selection or selection_ports(site.market, site)
        return deliver(owner, site.access, plan, sel, ports or ports_of(site), None)
