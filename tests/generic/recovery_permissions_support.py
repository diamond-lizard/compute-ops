#!/usr/bin/env python3
# Script operators and interrupted deletions for recovery permission tests.
"""Local state is real and disposable; only the operator's answers are scripted."""

import io
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from destroy_records import instance
from destroy_recovery_support import restore
from destroy_support import destroy_instance, destroy_volume, site
from fake_terminal import FakeTerminal
from operation_support import decision
from recovery_execution_support import approve, refused
from resource_fixtures import adopted, live
from state_fixtures import viewed

from compute_ops.core.confirmation import Confirmation
from compute_ops.core.state.locks import writer
from compute_ops.core.state.operation_handoff import debit
from compute_ops.core.state.recovery import pending_recovery
from compute_ops.providers.base.identity import ResourceKind

if TYPE_CHECKING:
    from pathlib import Path

    from destroy_support import Site
    from fake_transport import ScriptedTransport

    from compute_ops.core.destroy_preview import DestructionPreview
    from compute_ops.core.destroy_run import Plan
    from compute_ops.core.state.resources import Resource

NATIVE = {ResourceKind.INSTANCE: 9, ResourceKind.VOLUME: 11}


@dataclass(slots=True)
class Answers:
    """Answer each question once; no reply at all is the end of the input."""

    reply: str | None = "yes"
    asked: int = 0
    shown: io.StringIO = field(default_factory=io.StringIO)

    def __call__(self, _: str) -> str:
        """Count the question, then answer it or run out of input."""
        self.asked += 1
        if self.reply is None:
            raise EOFError
        return self.reply

    def plan(self, place: Site, *, terminal: bool = True) -> Plan:
        """Return the site's plan, answered by this operator with or without a tty."""
        stream = FakeTerminal() if terminal else io.StringIO()
        ask = Confirmation(ask=self, output=self.shown, input_stream=stream)
        return replace(place.plan(), confirmation=ask)


def restored_kind(parent: Path, kind: ResourceKind) -> Site:
    """Record instance 9 or volume 11, then restore a copy so recovery is pending."""
    place = site(parent)
    if kind is ResourceKind.INSTANCE:
        instance(place)
    else:
        adopted(place.bound, str(NATIVE[kind]), kind)
    restore(place)
    return place


def destroy_kind(
    place: Site,
    kind: ResourceKind,
    transport: ScriptedTransport,
    plan: Plan,
    preview: DestructionPreview | None = None,
) -> None:
    """Destroy the site's recorded instance 9 or volume 11."""
    if kind is ResourceKind.INSTANCE:
        destroy_instance(place, transport, plan, preview=preview)
    else:
        destroy_volume(place, transport, plan=plan, preview=preview)


def gated(place: Site) -> bool:
    """Return whether the restoration recovery gate is still pending."""
    with viewed(place.bound.root) as db:
        return pending_recovery(db) is not None


def interrupted(place: Site, recorded: Resource, *, last: bool = False) -> None:
    """Leave an approved two-try deletion whose latest send was cut off in flight."""
    with writer(place.bound.root) as owner:
        intent, target = approve(owner, live(recorded))
        if last:
            intent = refused(owner, intent, target)
        debit(owner, decision(owner, 103), intent, target)
