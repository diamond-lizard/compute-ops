#!/usr/bin/env python3
# Build destruction sites whose restored copy still awaits its recovery.
"""Real recorded instances, restored through publication, answered at a terminal."""

import io
from dataclasses import replace
from typing import TYPE_CHECKING

from destroy_records import instance, pinned_instance
from destroy_support import destroy_instance, site
from fake_terminal import FakeTerminal
from installation_support import restore_copy

from vast_engine.confirmation import Confirmation
from vast_engine.destroy_preview import instance_preview, volume_preview
from vast_engine.identity import ResourceKind
from vast_engine.preview_local import read_recorded
from vast_engine.state.snapshots import local_evidence

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from destroy_support import Site
    from fake_transport import ScriptedTransport

    from vast_engine.destroy_flow import Plan
    from vast_engine.destroy_preview import DestructionPreview
    from vast_engine.state.resources import Resource


def restore(place: Site) -> None:
    """Restore a copy of the site's root so recovery is pending."""
    root = place.bound.root
    restore_copy(root, local_evidence(root).observed)


def restored_site(parent: Path, *, pinned: bool = False) -> tuple[Site, Resource]:
    """Record instance 9, optionally pinned, then restore a copy of the root."""
    place = site(parent)
    recorded = pinned_instance(place) if pinned else instance(place)
    restore(place)
    return place, recorded


def asked(place: Site, during: Callable[[], None] | None = None) -> Plan:
    """Return the site's plan, confirmed by answering a prompt at a terminal.

    ``during`` runs while the operator is at the prompt, before the answer.
    """

    def answer(_: str) -> str:
        if during is not None:
            during()
        return "yes"

    confirm = Confirmation(
        ask=answer, output=io.StringIO(), input_stream=FakeTerminal()
    )
    return replace(place.plan(), confirmation=confirm)


def bound_preview(
    place: Site, kind: ResourceKind = ResourceKind.INSTANCE, vast_id: int = 9
) -> DestructionPreview:
    """Describe a target, bound to the recovery that is really pending now."""
    shown = (
        instance_preview(vast_id, "worker", 0.4, 3.0)
        if kind is ResourceKind.INSTANCE
        else volume_preview(vast_id, "disk", 20)
    )
    seen = read_recorded(place.access, kind, vast_id)
    return replace(shown, recovery=seen.recovery)


def destroy_interactively(
    place: Site, transport: ScriptedTransport, plan: Plan | None = None
) -> None:
    """Destroy instance 9 with an answered prompt and a preview bound to recovery."""
    destroy_instance(
        place,
        transport,
        asked(place) if plan is None else plan,
        preview=bound_preview(place),
    )
