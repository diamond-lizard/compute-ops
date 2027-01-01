#!/usr/bin/env python3
# Destroy and resume through the real services.
"""The model hears of a confirmation only where the operator could give one."""

from contextlib import suppress
from dataclasses import replace
from io import StringIO
from typing import TYPE_CHECKING

from destroy_support import Naps
from fake_terminal import FakeTerminal
from model_ledger import TRIES
from model_refusals import REFUSALS, refused
from rental_model_support import Killed
from shown_support import shown
from state_support import ACCOUNT

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.deletion_port import Target
from compute_ops.core.destroy_resume import resume_interrupted
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.destroy_run import Plan, destroy
from compute_ops.core.state.deletion_types import DeleteBudget
from compute_ops.core.state.locks import writer
from compute_ops.providers.base.identity import ResourceId, ResourceKind

if TYPE_CHECKING:
    from model_ledger import Key
    from model_port import Provider
    from model_site import Site

    from compute_ops.core.destroy_preview import DestructionPreview


def interactive() -> Confirmation:
    """Answer yes at a terminal."""
    terminal = FakeTerminal()
    return Confirmation(ask=lambda _: "yes", output=StringIO(), input_stream=terminal)


def targets(world: Provider) -> list[Key]:
    """List what an operator can name: shown, or named by a create reply."""
    return [k for k in world.live if k not in world.hidden or k in world.replied]


def _preview(site: Site, key: Key) -> DestructionPreview:
    preview = shown(site, ResourceKind(key[0]), key[1])
    if key not in site.world.hidden:
        return preview
    # As the product previews an unlisted target: sent to anyway, or absent.
    owed = preview.read is not None and preview.read.sends_first
    return replace(preview, unlisted=owed, absent=not owed)


def destroy_one(site: Site, pick: int, fault: str, *, advance: bool) -> None:
    """Destroy one known resource, confirmed in advance or at the prompt."""
    keys = targets(site.world)
    key = keys[pick % len(keys)]
    if advance and site.ledger.recovering:
        site.note("I4 advance destroy during recovery")
    else:
        site.ledger.grant(key)
    given = Confirmation(given_in_advance=True, output=StringIO())
    confirmation = given if advance else interactive()
    sent = len(site.world.sends)
    site.world.origin = "advance" if advance else "destroy"
    site.world.fault = fault
    target = Target(ResourceId("vast", key[1]), ResourceKind(key[0]))
    try:
        with suppress(Killed):
            preview = _preview(site, key)
            plan = Plan(confirmation, DeleteBudget(TRIES, 30), Naps())
            destroy(site.world, site.access, target, preview, plan)
    except REFUSALS as error:
        refused(site, "destroy", error)
    if len(site.world.sends) > sent:
        site.note("destroy sent")


def resume_deletes(site: Site, fault: str) -> None:
    """Resume interrupted explicit deletions, as the next rental does."""
    resolve = {"vast": Resolved(site.world, ACCOUNT)}.get
    sent = len(site.world.sends)
    site.world.origin, site.world.fault = "resume", fault
    if site.retired_live():
        site.note("I4 resume with a retired consent on a live resource")
    try:
        with suppress(Killed), writer(site.bound.root) as owner:
            resume_interrupted(owner, site.access, resolve, Naps())
    except REFUSALS as error:
        refused(site, "resume", error)
    if len(site.world.sends) > sent:
        site.note("resume sent")
