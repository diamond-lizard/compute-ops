#!/usr/bin/env python3
# Imported by the charge assessment before it closes any target seen as absent.
"""A missing target that may still bill is unknown to the assessment, never gone."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.send_first import absence_settles

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_charge_observe import Seen


def _judged(root: Path, item: Seen) -> Seen:
    fact = item.fact
    if item.presence is not Presence.ABSENT or absence_settles(
        root, fact.identity, fact.kind
    ):
        return item
    return replace(item, presence=Presence.UNKNOWN)


def judged(root: Path, batch: tuple[Seen, ...]) -> tuple[Seen, ...]:
    """Keep each unseen or not yet sent to instance unknown instead of absent."""
    return tuple(_judged(root, item) for item in batch)
