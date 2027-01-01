#!/usr/bin/env python3
# Hold one disposable installation, its scripted account and its model.
"""Each lifecycle sequence gets its own state; only the provider is scripted."""

from dataclasses import dataclass, field
from pathlib import Path
from tempfile import mkdtemp
from typing import TYPE_CHECKING

from fake_access import Ticks
from model_ledger import Ledger
from model_port import Provider
from state_fixtures import ScriptedOwner, bind, viewed
from state_support import ACCOUNT

from compute_ops.core.state.recovery import pending_recovery
from compute_ops.core.state_access import StateAccess

if TYPE_CHECKING:
    from collections import Counter

    from model_ledger import Key
    from state_fixtures import Bound

    from compute_ops.core.state.backup_manifest import BackupManifest

_PENDING = (
    "SELECT d.authority, d.kind, d.native_id, count(t.ordinal) FROM deletion d "
    "LEFT JOIN delete_try t USING (delete_id) WHERE d.outcome = ? "
    "AND d.retired_at IS NULL AND d.resolved_at IS NULL GROUP BY d.delete_id"
)


@dataclass(frozen=True, slots=True)
class Saved:
    """One backup, and what was unknown and consented to when it was taken."""

    path: Path
    manifest: BackupManifest
    uncertain: frozenset[str]
    consented: frozenset[Key]


@dataclass(slots=True)
class Site:
    """The real state, the scripted account and the independent model."""

    base: Path
    bound: Bound
    access: StateAccess
    ledger: Ledger
    world: Provider
    backups: list[Saved] = field(default_factory=list)

    @property
    def seen(self) -> Counter[str]:
        """Return how often each thing was reached."""
        return self.ledger.reached

    def note(self, name: str) -> None:
        """Count one thing which was reached."""
        self.ledger.reached[name] += 1

    def retired_live(self) -> bool:
        """Say whether a resource is live whose consent a restore retired."""
        return not self.ledger.retired.isdisjoint(self.world.live)


def new_site(parent: Path) -> Site:
    """Publish a fresh installation in a new private directory below parent."""
    base = Path(mkdtemp(dir=parent))
    bound = bind(base)
    (base / "scratch").mkdir(mode=0o700)
    access = StateAccess(bound.root, ScriptedOwner((ACCOUNT,)), Ticks())
    ledger = Ledger()
    return Site(base, bound, access, ledger, Provider(ledger))


def check(site: Site) -> None:
    """Require every invariant against the requests seen and the saved state."""
    with viewed(site.bound.root) as db:
        rows = db.execute(_PENDING, ("pending",)).fetchall()
        gate = pending_recovery(db) is not None
    for authority, kind, native, used in rows:
        site.ledger.charged(authority, (kind, native), used)
    assert not site.ledger.violations, site.ledger.violations
    assert gate == site.ledger.recovering, "recovery state differs from the model"
