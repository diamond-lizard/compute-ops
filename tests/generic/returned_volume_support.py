#!/usr/bin/env python3
# Arrange failed rentals whose instance is gone and whose fresh volume remains.
"""Real state throughout; the port scripts what each complete listing shows."""

from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

from create_attempt_support import Lookup
from destroy_resume_support import KindPort
from rental_fixtures import running
from rental_later_recovery_support import lines
from resource_fixtures import absent, live
from state_fixtures import committed, viewed

from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state.release_evidence import ReleaseReason, Settlement
from compute_ops.core.state.settlement import release_attempt
from compute_ops.core.state.sightings import record_sighting
from compute_ops.providers.base.provider_observation import CompleteNegative

if TYPE_CHECKING:
    from destroy_support import Site
    from rent_preview_support import Scene

    from compute_ops.core.deletion_port import Target
    from compute_ops.core.rent_types import Preflight
    from compute_ops.core.state.rental import Rental


@dataclass(slots=True)
class Surveyed(KindPort):
    """Show each instance as scripted; an unnamed one is never listed."""

    shows: dict[str, list[Presence]] = field(default_factory=dict)
    surveys: list[tuple[str, str]] = field(default_factory=list)

    def survey(self, instance: Target | None, label: str) -> Presence:
        """Answer in turn, repeating the last, and remember what was asked."""
        native = "" if instance is None else instance.identity.native_id
        self.surveys.append((native, label))
        answers = self.shows.get(native, [Presence.ABSENT])
        return answers.pop(0) if len(answers) > 1 else answers[0]


def gone_rental(place: Site, policy: Rental, volume: str, native: str) -> str:
    """Fail a fresh rental by its instance vanishing; return the instance label."""
    bound = place.bound
    with running(bound, policy) as run:
        run.confirm(volume)
        run.dispatch_instance()
        machine = run.confirm(native)
    target = machine.target
    with writer(bound.root) as owner, committed(owner, bound.account) as db:
        record_sighting(db, target.identity, target.kind, 7)
    absent(bound, live(machine), 20)
    return target.label


def released_rental(place: Site, policy: Rental, volume: str) -> str:
    """Release a fresh rental's unclear instance create; return its label."""
    with running(place.bound, policy) as run:
        run.confirm(volume)
        sent = run.dispatch_instance()
        run.unclear()
    answer = Settlement(
        sent.attempt_id,
        sent.quote.kind,
        sent.label,
        negative=True,
        decision=ReleaseReason.SETTLEMENT,
    )
    account = place.bound.account
    with writer(place.bound.root) as owner, committed(owner, account) as db:
        release_attempt(db, account, answer, 30)
    return sent.label


def recovering(scene: Scene, port: KindPort) -> Preflight:
    """Let earlier rentals be cleaned up through this port."""
    adapter = Adapter(Resolved(port, scene.account), Lookup([CompleteNegative()]))
    ports = Ports(lambda _: adapter, lines, lambda _: None)
    return replace(scene.preflight(), recovery=ports)


def charged(place: Site) -> list[tuple[str, str]]:
    """List each charged try's kind and target ID."""
    with viewed(place.bound.root) as db:
        rows = db.execute(
            "SELECT d.kind, d.native_id FROM deletion d "
            "JOIN delete_try t USING (delete_id) ORDER BY d.native_id, t.ordinal"
        )
        return [(kind, native) for kind, native in rows]
