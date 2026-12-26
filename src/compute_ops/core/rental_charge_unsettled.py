#!/usr/bin/env python3
# Imported by the charge assessment before it closes any target seen as absent.
"""A missing target that may still bill is unknown to the assessment, never gone."""

from dataclasses import replace
from typing import TYPE_CHECKING

from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume_results import what
from compute_ops.core.state.database import snapshot
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.installation import installation
from compute_ops.core.state.outstanding import Obligation
from compute_ops.core.state.schema import StateError
from compute_ops.core.state.send_first import absence_settles
from compute_ops.core.state.volume_owner import made_for
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from compute_ops.core.destroy_resume_results import Resolver
    from compute_ops.core.rental_charge_observe import Seen
    from compute_ops.core.state.rental_charge_facts import Fact


def _label_listed(root: Path, fact: Fact, resolve: Resolver) -> bool:
    """Say whether one listing shows the label of this volume's instance."""
    with installation(root) as tree, snapshot(tree) as db:
        found = made_for(db, fact.identity)
    port = resolve(fact.identity.provider)
    if found is None or port is None:
        return False
    try:
        return port.port.survey(None, found.label) is Presence.LIVE
    except port.refusals:
        return False


def _judged(root: Path, item: Seen, resolve: Resolver) -> Seen:
    fact = item.fact
    live = item.presence is Presence.LIVE
    if fact.obligation is Obligation.LABELLED and live:
        if not _label_listed(root, fact, resolve):
            return replace(item, fact=replace(fact, obligation=Obligation.RESUME))
        return item
    # An unseen instance is settled before the assessment, which says so; never here.
    if item.presence is not Presence.ABSENT or absence_settles(
        root, fact.identity, fact.kind, sighted=False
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


def judged(root: Path, batch: tuple[Seen, ...], resolve: Resolver) -> tuple[Seen, ...]:
    """Keep each unseen or not yet sent to instance unknown instead of absent.

    A volume held only for an instance found by its label is one still to be
    deleted unless a listing shows that label.
    """
    return tuple(_judged(root, item, resolve) for item in batch)
