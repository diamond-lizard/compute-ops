#!/usr/bin/env python3
# Build interrupted rentals and run a later rent's recheck over real disposable state.
"""Real writer, locks and state; only the provider and pin reader are scripted."""

from dataclasses import dataclass, field
from itertools import count
from typing import TYPE_CHECKING

from attempt_support import FRESH, POLICY
from bootstrap_support import ENDPOINT, run_of
from port_script_support import Surveys
from rental_fixtures import running
from state_fixtures import bind, viewed

from compute_ops.core import pin_bootstrap
from compute_ops.core.destroy_resume_results import Resolved
from compute_ops.core.readiness_deadlines import Deadline
from compute_ops.core.rental_recovery import recover_rentals
from compute_ops.core.rental_recovery_ports import Adapter, Ports
from compute_ops.core.state.deletion_types import Presence
from compute_ops.core.state.locks import writer
from compute_ops.core.state_access import StateAccess

if TYPE_CHECKING:
    from pathlib import Path

    from create_attempt_support import Lookup
    from state_fixtures import Bound

    from compute_ops.core.deletion_port import Sent, Target
    from compute_ops.core.rental_recovery_report import Recovery
    from compute_ops.providers.base.verified_account import VerifiedAccount


@dataclass(slots=True)
class Port(Surveys):
    """Never reports a live target and fails the test on any deletion request."""

    looked: list[tuple[Target, bool]] = field(default_factory=list)

    def observe(self, target: Target, *, inventory: bool = False) -> Presence:
        """Record the read and give no conclusive answer."""
        self.looked.append((target, inventory))
        return Presence.UNKNOWN

    def send(self, target: Target) -> Sent:
        """Refuse: nothing in these scenes may be deleted."""
        message = f"unexpected deletion request for {target}"
        raise AssertionError(message)


def lines(path: Path) -> tuple[str, ...]:
    """Read fingerprints as whitespace-separated words of the slot file."""
    return tuple(path.read_text().split())


def rows(bound: Bound, sql: str) -> list[tuple[object, ...]]:
    """Read one fresh snapshot of the installation."""
    with viewed(bound.root) as db:
        return [tuple(row) for row in db.execute(sql)]


def interrupted(parent: Path, stage: str) -> Bound:
    """Leave a crashed rental: an unsent instance, an unclear volume or instance."""
    bound = bind(parent)
    with running(bound, POLICY if stage == "sent" else FRESH) as ex:
        if stage == "instance":
            ex.confirm("0011")
            ex.dispatch_instance()
        if stage != "sent":
            ex.unclear()
    return bound


def bootstrapped(parent: Path, text: str, *, settled: bool = False) -> Bound:
    """Crash after SSH was recorded with a first-use file holding ``text``."""
    bound = bind(parent)
    with running(bound) as ex:
        run = run_of(ex)
        boot = pin_bootstrap.begin_bootstrap(run, ex.confirm("0009"), ENDPOINT)
        pin_bootstrap.record_connection(run, boot)
        boot.known_hosts.write_text(text)
        if settled:
            seen = pin_bootstrap.read_bootstrap_pin(run, boot, lines)
            stage = Deadline(60, lambda: 0)
            pin_bootstrap.commit_bootstrap_pin(run, boot, seen, stage)
    return bound


def recover(
    bound: Bound, lookup: Lookup, proof: VerifiedAccount | None = None
) -> tuple[Recovery, Port]:
    """Run a later rent's recheck under a fresh writer with scripted answers."""
    port = Port()
    adapter = Adapter(Resolved(port, proof or bound.account), lookup)
    ports = Ports(lambda _: adapter, lines, lambda _: None)
    access = StateAccess(bound.root, lambda: bound.account, count(100).__next__)
    with writer(bound.root) as owner:
        return recover_rentals(owner, access, ports), port
