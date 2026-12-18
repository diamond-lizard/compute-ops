#!/usr/bin/env python3
# Record the exact installation identity behind checked pin evidence.
"""What a checked connection learned about a pin, and which installation held it."""

from dataclasses import dataclass
from typing import TYPE_CHECKING

from vast_engine.state.database import snapshot
from vast_engine.state.installation import installation
from vast_engine.state.transactions import stamp

if TYPE_CHECKING:
    from pathlib import Path

    from vast_engine.state.pin_standing import PinUse
    from vast_engine.state.pins import HostKey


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
