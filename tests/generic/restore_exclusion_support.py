#!/usr/bin/env python3
# Run a real restoration in a spawned child which pauses around the exchange.
"""Only the real rename is decorated; the restore, locks and storage are real."""

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from pin_support import fingerprints
from publication_support import storage
from restore_install_crash_support import CLOCK, Agree, Untouchable

from compute_ops.core.recovery.install_ports import InstallPorts, RestoreInput
from compute_ops.core.recovery.install_published import Installed
from compute_ops.core.recovery.install_run import install_snapshot
from compute_ops.core.state.filesystem import native_filesystem

if TYPE_CHECKING:
    from multiprocessing.connection import Connection
    from pathlib import Path

    from compute_ops.core.state.filesystem import Filesystem
    from compute_ops.core.state.native_rename import Move


def _pause(channel: Connection, moment: str) -> None:
    """Report the moment, then wait for the parent with a bounded lifetime."""
    channel.send_bytes(moment.encode())
    assert channel.poll(30)
    channel.recv_bytes()


@dataclass(frozen=True, slots=True)
class Gate:
    """Pause on both sides of the real exchange of the active tree."""

    channel: Connection
    native: Filesystem

    def rename(self, fd: int, old: str, new: str, mode: Move) -> None:
        """Perform the real rename between two reports."""
        if new == "active":
            _pause(self.channel, "before")
        self.native.rename(fd, old, new, mode)
        if new == "active":
            _pause(self.channel, "after")


def restore_paused(
    root: Path, backup: Path, scratch: Path, channel: Connection
) -> None:
    """Run the real coordinator, then report the installed identity."""
    with channel:
        native = native_filesystem()
        gated = replace(native, rename=Gate(channel, native).rename)
        ports = InstallPorts(
            confirm=Agree(gap=False),
            accounts=Untouchable(),
            pins=fingerprints,
            clock=lambda: CLOCK,
        )
        media = storage(root.parent, gated)
        request = RestoreInput(root=root, source=backup, scratch=scratch, storage=media)
        result = install_snapshot(request, ports)
        assert isinstance(result, Installed)
        channel.send_bytes(result.stamp.installation_id.encode())
