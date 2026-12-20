#!/usr/bin/env python3
# Record the exact installation identity behind checked pin evidence.
"""What a checked connection learned about a pin, and which installation held it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from compute_ops.core.state.database import snapshot
from compute_ops.core.state.installation import installation
from compute_ops.core.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.state.pin_standing import PinUse
    from compute_ops.core.state.pins import HostKey


@dataclass(frozen=True, slots=True)
class PinEvidence:
    """A pin judged current, with the record, bytes and installation it was on.

    The installation is part of the evidence because two restored installations
    can hold an identical carried record and an identical file.
    """

    use: PinUse
    saved: HostKey
    payload: bytes
    installation_id: str


def current_installation(root: Path) -> str:
    """Name the installation now in place, before any provider is asked."""
    with installation(root) as tree, snapshot(tree) as db:
        return stamp(db).installation_id
