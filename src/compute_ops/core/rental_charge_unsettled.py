#!/usr/bin/env python3
# Imported by the charge assessment before it closes any target seen as absent.
"""A missing target that may still bill is unknown to the assessment, never gone."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import what
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.outstanding import Obligation
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import absence_settles
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.rental_charge_observe import Seen
    from compute_ops.core.state.rental_charge_facts import Fact


def _judged(root: Path, item: Seen) -> Seen:
    fact = item.fact
    if item.presence is not Presence.ABSENT or absence_settles(
        root, fact.identity, fact.kind
    ):
        return item
    return replace(item, presence=Presence.UNKNOWN)


def require_not_resumable(seen: tuple[Seen, ...]) -> None:
    """Refuse a live target with a deletion still to do; recovery owns it.

    A volume with no deletion on record is what a failed rental still has to
    clean up once its instance is gone.
    """
    for item in seen:
        if item.presence is Presence.LIVE and item.fact.obligation is Obligation.RESUME:
            raise StateError(_unfinished(item.fact))


def _unfinished(fact: Fact) -> str:
    target = Target(fact.identity, fact.kind)
    if fact.kind is ResourceKind.VOLUME and fact.outcome is None:
        return (
            f"A failed rental's {what(target)} still has to be deleted; "
            "run the rental again to do that"
        )
    message = f"Resume the pending deletion of live {what(target)} first"
    if fact.kind is ResourceKind.VOLUME:
        return f"{message}; run the rental again to do that"
    return message


def judged(root: Path, batch: tuple[Seen, ...]) -> tuple[Seen, ...]:
    """Keep each unseen or not yet sent to instance unknown instead of absent."""
    return tuple(_judged(root, item) for item in batch)
